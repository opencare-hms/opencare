# SPDX-License-Identifier: AGPL-3.0-or-later
"""Casi d'uso materno-infantili e anagrafe vaccinale."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from opencare.core.config import Settings
from opencare.core.errors import AppError
from opencare.core.ids import new_ulid
from opencare.core.pdf import SimplePdfRenderer
from opencare.core.timeutil import naive_utc, utcnow
from opencare.db.models import (
    Delivery,
    Newborn,
    PatientNextOfKin,
    Pregnancy,
    PrenatalVisit,
    Vaccination,
    VaccinationCertificate,
    Vaccine,
)
from opencare.domain import enums
from opencare.domain.actor import Actor
from opencare.repositories.maternal import MaternalRepository
from opencare.services.audit import AuditService
from opencare.services.patients import PatientService

PDF_RENDERER = SimplePdfRenderer()
_GESTATION_DAYS = 280


def _as_date(value: Any) -> date | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value))


def _as_datetime(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return naive_utc(value)
    return naive_utc(datetime.fromisoformat(str(value).replace("Z", "+00:00")))


def _gestational_week(lmp: date | None, when: date) -> int | None:
    if lmp is None:
        return None
    return max(0, (when - lmp).days // 7)


class MaternalService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self.session = session
        self.settings = settings
        self.repo = MaternalRepository(session)
        self.audit = AuditService(session)
        self.patients = PatientService(session, settings)

    # -- gravidanza -------------------------------------------------------
    async def create_pregnancy(
        self, *, actor: Actor, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        patient = await self.repo.patient(str(data.get("patient_id") or ""))
        if patient is None:
            raise AppError(404, "patient.not_found")
        if patient.status != "ACTIVE":
            raise AppError(409, "maternal.patient_not_active", {"status": patient.status})
        if await self.repo.active_pregnancy(patient.id) is not None:
            raise AppError(409, "maternal.pregnancy_already_open", {"patient_id": patient.id})
        lmp = _as_date(data.get("lmp"))
        edd = _as_date(data.get("edd"))
        if lmp is None and edd is None:
            raise AppError(422, "maternal.lmp_or_edd_required")
        if edd is None and lmp is not None:
            edd = lmp + timedelta(days=_GESTATION_DAYS)
        if lmp is None and edd is not None:
            lmp = edd - timedelta(days=_GESTATION_DAYS)
        risk = str(data.get("risk_level") or "LOW").upper()
        if risk not in enums.PREGNANCY_RISK_LEVELS:
            raise AppError(422, "maternal.risk_level_invalid", {"risk_level": risk})
        gravida = int(data.get("gravida") or 1)
        para = int(data.get("para") or 0)
        if gravida < 1 or para < 0 or para > gravida:
            raise AppError(422, "maternal.obstetric_history_invalid")
        pregnancy = Pregnancy(
            id=new_ulid(),
            patient_id=patient.id,
            lmp=lmp,
            edd=edd,
            gravida=gravida,
            para=para,
            risk_level=risk,
            status="ACTIVE",
            started_at=utcnow(),
            notes_enc=data.get("notes"),
        )
        await self.repo.add_pregnancy(pregnancy)
        await self.session.flush()
        await self.audit.record(
            action="maternal.pregnancy_opened",
            entity="pregnancy",
            entity_id=pregnancy.id,
            patient_id=patient.id,
            actor=actor,
            reason=f"G{gravida}P{para} edd={edd}",
        )
        await self.session.commit()
        return await self.pregnancy_detail(pregnancy.id)

    async def pregnancy_detail(self, pregnancy_id: str) -> dict[str, Any]:
        pregnancy = await self.repo.pregnancy(pregnancy_id)
        if pregnancy is None:
            raise AppError(404, "maternal.pregnancy_not_found")
        patient = await self.repo.patient(pregnancy.patient_id)
        visits = await self.repo.visits(pregnancy.id)
        delivery = await self.repo.delivery_by_pregnancy(pregnancy.id)
        return {
            "pregnancy": {
                "id": pregnancy.id,
                "patient_id": pregnancy.patient_id,
                "lmp": pregnancy.lmp,
                "edd": pregnancy.edd,
                "gravida": pregnancy.gravida,
                "para": pregnancy.para,
                "risk_level": pregnancy.risk_level,
                "status": pregnancy.status,
                "started_at": pregnancy.started_at,
                "closed_at": pregnancy.closed_at,
                "notes": pregnancy.notes_enc,
            },
            "patient": {
                "patient_id": patient.id if patient else None,
                "chart_number": patient.chart_number if patient else None,
                "last_name": patient.last_name if patient else None,
                "first_name": patient.first_name if patient else None,
                "birth_date": patient.birth_date if patient else None,
            },
            "visits": [
                {
                    "id": visit.id,
                    "visited_at": visit.visited_at,
                    "weight_kg": float(visit.weight_kg) if visit.weight_kg else None,
                    "pa_systolic": visit.pa_systolic,
                    "pa_diastolic": visit.pa_diastolic,
                    "gestational_week": visit.gestational_week,
                    "findings": visit.findings_enc,
                    "clinician_id": visit.clinician_id,
                    "encounter_id": visit.encounter_id,
                }
                for visit in visits
            ],
            "delivery": self._delivery_summary(delivery) if delivery else None,
        }

    async def add_visit(
        self, *, actor: Actor, pregnancy_id: str, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        pregnancy = await self.repo.pregnancy(pregnancy_id)
        if pregnancy is None:
            raise AppError(404, "maternal.pregnancy_not_found")
        if pregnancy.status != "ACTIVE":
            raise AppError(409, "maternal.pregnancy_not_active", {"status": pregnancy.status})
        visited_at = _as_datetime(data.get("visited_at")) or utcnow()
        encounter_id = data.get("encounter_id")
        if encounter_id and await self.repo.encounter(str(encounter_id)) is None:
            raise AppError(404, "encounter.not_found")
        weight = data.get("weight_kg")
        weight_kg = Decimal(str(weight)) if weight is not None else None
        if weight_kg is not None and not (20 <= weight_kg <= 300):
            raise AppError(422, "maternal.weight_invalid")
        systolic = data.get("pa_systolic")
        diastolic = data.get("pa_diastolic")
        if systolic is not None and not (40 <= int(systolic) <= 300):
            raise AppError(422, "maternal.pa_invalid")
        if diastolic is not None and not (20 <= int(diastolic) <= 200):
            raise AppError(422, "maternal.pa_invalid")
        week = data.get("gestational_week")
        visit = PrenatalVisit(
            id=new_ulid(),
            pregnancy_id=pregnancy.id,
            visited_at=visited_at,
            weight_kg=weight_kg,
            pa_systolic=int(systolic) if systolic is not None else None,
            pa_diastolic=int(diastolic) if diastolic is not None else None,
            gestational_week=int(week)
            if week is not None
            else _gestational_week(pregnancy.lmp, visited_at.date()),
            findings_enc=data.get("findings"),
            clinician_id=actor.user_id or "",
            encounter_id=str(encounter_id) if encounter_id else None,
        )
        await self.repo.add_visit(visit)
        if data.get("risk_level"):
            risk = str(data["risk_level"]).upper()
            if risk not in enums.PREGNANCY_RISK_LEVELS:
                raise AppError(422, "maternal.risk_level_invalid", {"risk_level": risk})
            pregnancy.risk_level = risk
        await self.session.flush()
        await self.audit.record(
            action="maternal.prenatal_visit",
            entity="pregnancy",
            entity_id=pregnancy.id,
            patient_id=pregnancy.patient_id,
            actor=actor,
            reason=f"settimana={visit.gestational_week}",
        )
        await self.session.commit()
        return await self.pregnancy_detail(pregnancy.id)

    # -- parto ------------------------------------------------------------
    async def record_delivery(
        self, *, actor: Actor, pregnancy_id: str, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        pregnancy = await self.repo.pregnancy(pregnancy_id)
        if pregnancy is None:
            raise AppError(404, "maternal.pregnancy_not_found")
        if pregnancy.status != "ACTIVE":
            raise AppError(409, "maternal.pregnancy_not_active", {"status": pregnancy.status})
        if await self.repo.delivery_by_pregnancy(pregnancy.id) is not None:
            raise AppError(409, "maternal.delivery_exists")
        mode = str(data.get("mode") or "").upper()
        if mode not in enums.DELIVERY_MODES:
            raise AppError(422, "maternal.delivery_mode_invalid", {"mode": mode})
        delivered_at = _as_datetime(data.get("delivered_at")) or utcnow()
        admission_id = data.get("admission_id")
        delivery = Delivery(
            id=new_ulid(),
            pregnancy_id=pregnancy.id,
            started_at=_as_datetime(data.get("started_at")),
            delivered_at=delivered_at,
            mode=mode,
            gestational_week=data.get("gestational_week")
            or _gestational_week(pregnancy.lmp, delivered_at.date()),
            complications_enc=data.get("complications"),
            midwife_id=data.get("midwife_id") or actor.user_id,
            clinician_id=data.get("clinician_id") or actor.user_id,
            admission_id=str(admission_id) if admission_id else None,
        )
        await self.repo.add_delivery(delivery)
        pregnancy.status = "DELIVERED"
        pregnancy.closed_at = delivered_at
        await self.session.flush()
        mother = await self.repo.patient(pregnancy.patient_id)
        for entry in data.get("newborns") or []:
            await self._add_newborn(
                actor=actor,
                delivery=delivery,
                mother=mother,
                entry=entry,
                delivered_at=delivered_at,
            )
        await self.audit.record(
            action="maternal.delivery_recorded",
            entity="delivery",
            entity_id=delivery.id,
            patient_id=pregnancy.patient_id,
            actor=actor,
            reason=f"mode={mode} newborns={len(data.get('newborns') or [])}",
        )
        await self.session.commit()
        return await self.delivery_detail(delivery.id)

    async def _add_newborn(
        self,
        *,
        actor: Actor,
        delivery: Delivery,
        mother,
        entry: Mapping[str, Any],
        delivered_at: datetime,
    ) -> None:
        patient_id = entry.get("patient_id")
        if patient_id:
            patient = await self.repo.patient(str(patient_id))
            if patient is None:
                raise AppError(404, "patient.not_found", {"patient_id": patient_id})
        else:
            sex = str(entry.get("sex") or "U").upper()
            if sex not in enums.SEX_VALUES:
                raise AppError(422, "maternal.newborn_sex_invalid", {"sex": sex})
            created = await self.patients.create(
                actor=actor,
                data={
                    "last_name": entry.get("last_name") or mother.last_name,
                    "first_name": entry.get("first_name") or "Neonato",
                    "birth_date": delivered_at.date().isoformat(),
                    "sex": sex,
                    "birth_place": mother.birth_place,
                },
                force=True,
            )
            patient = created
            self.session.add(
                PatientNextOfKin(
                    id=new_ulid(),
                    patient_id=patient.id,
                    full_name=f"{mother.first_name} {mother.last_name}",
                    relationship="Madre",
                    is_legal_guardian=True,
                    created_by=actor.user_id or "",
                )
            )
        outcome = str(entry.get("outcome") or "ALIVE").upper()
        if outcome not in enums.NEWBORN_OUTCOMES:
            raise AppError(422, "maternal.newborn_outcome_invalid", {"outcome": outcome})
        apgar_1 = entry.get("apgar_1")
        apgar_5 = entry.get("apgar_5")
        for value in (apgar_1, apgar_5):
            if value is not None and not (0 <= int(value) <= 10):
                raise AppError(422, "maternal.apgar_invalid")
        await self.repo.add_newborn(
            Newborn(
                id=new_ulid(),
                delivery_id=delivery.id,
                patient_id=patient.id,
                apgar_1=int(apgar_1) if apgar_1 is not None else None,
                apgar_5=int(apgar_5) if apgar_5 is not None else None,
                weight_g=entry.get("weight_g"),
                length_cm=Decimal(str(entry["length_cm"]))
                if entry.get("length_cm") is not None
                else None,
                sex=patient.sex,
                outcome=outcome,
            )
        )
        await self.session.flush()

    def _delivery_summary(self, delivery: Delivery) -> dict[str, Any]:
        return {
            "id": delivery.id,
            "pregnancy_id": delivery.pregnancy_id,
            "started_at": delivery.started_at,
            "delivered_at": delivery.delivered_at,
            "mode": delivery.mode,
            "gestational_week": delivery.gestational_week,
            "complications": delivery.complications_enc,
            "midwife_id": delivery.midwife_id,
            "clinician_id": delivery.clinician_id,
            "admission_id": delivery.admission_id,
        }

    async def delivery_detail(self, delivery_id: str) -> dict[str, Any]:
        delivery = await self.repo.delivery(delivery_id)
        if delivery is None:
            raise AppError(404, "maternal.delivery_not_found")
        pregnancy = await self.repo.pregnancy(delivery.pregnancy_id)
        patient = await self.repo.patient(pregnancy.patient_id) if pregnancy else None
        newborns = []
        for newborn in await self.repo.newborns(delivery.id):
            child = await self.repo.patient(newborn.patient_id)
            newborns.append(
                {
                    "id": newborn.id,
                    "patient_id": newborn.patient_id,
                    "chart_number": child.chart_number if child else None,
                    "last_name": child.last_name if child else None,
                    "first_name": child.first_name if child else None,
                    "sex": newborn.sex,
                    "apgar_1": newborn.apgar_1,
                    "apgar_5": newborn.apgar_5,
                    "weight_g": newborn.weight_g,
                    "length_cm": float(newborn.length_cm) if newborn.length_cm else None,
                    "outcome": newborn.outcome,
                }
            )
        return {
            "delivery": self._delivery_summary(delivery),
            "patient": {
                "patient_id": patient.id if patient else None,
                "chart_number": patient.chart_number if patient else None,
                "last_name": patient.last_name if patient else None,
                "first_name": patient.first_name if patient else None,
            },
            "newborns": newborns,
        }

    # -- vaccinazioni -----------------------------------------------------
    async def vaccines(self, *, active_only: bool) -> list[Vaccine]:
        return await self.repo.vaccines(active_only=active_only)

    async def create_vaccine(
        self, *, actor: Actor, data: Mapping[str, Any]
    ) -> Vaccine:
        code = str(data.get("code") or "").strip().upper()
        if not code:
            raise AppError(422, "vaccination.vaccine_code_required")
        if await self.repo.vaccine_by_code(code) is not None:
            raise AppError(409, "vaccination.vaccine_exists", {"code": code})
        doses = int(data.get("doses_required") or 1)
        if doses < 1:
            raise AppError(422, "vaccination.doses_invalid")
        vaccine = Vaccine(
            id=new_ulid(),
            code=code,
            name_key=str(data.get("name_key") or f"vaccine.{code.lower()}"),
            doses_required=doses,
            interval_days=data.get("interval_days"),
            active=bool(data.get("active", True)),
        )
        await self.repo.add_vaccine(vaccine)
        await self.audit.record(
            action="vaccination.vaccine_created",
            entity="vaccine",
            entity_id=vaccine.id,
            actor=actor,
            reason=code,
        )
        await self.session.commit()
        return vaccine

    async def vaccinations(
        self, *, patient_id: str | None, limit: int
    ) -> list[dict[str, Any]]:
        return await self.repo.vaccinations(patient_id=patient_id, limit=limit)

    async def add_vaccination(
        self, *, actor: Actor, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        patient = await self.repo.patient(str(data.get("patient_id") or ""))
        if patient is None:
            raise AppError(404, "patient.not_found")
        vaccine = await self.repo.vaccine(str(data.get("vaccine_id") or ""))
        if vaccine is None or not vaccine.active:
            raise AppError(404, "vaccination.vaccine_not_found")
        dose = int(data.get("dose_number") or 1)
        if not (1 <= dose <= vaccine.doses_required):
            raise AppError(
                422,
                "vaccination.dose_invalid",
                {"doses_required": vaccine.doses_required},
            )
        administered_on = _as_date(data.get("administered_on")) or utcnow().date()
        if administered_on > utcnow().date():
            raise AppError(422, "vaccination.date_in_future")
        if await self.repo.vaccination(patient.id, vaccine.id, dose) is not None:
            raise AppError(
                409, "vaccination.dose_already_recorded", {"dose_number": dose}
            )
        encounter_id = data.get("encounter_id")
        vaccination = Vaccination(
            id=new_ulid(),
            patient_id=patient.id,
            vaccine_id=vaccine.id,
            dose_number=dose,
            administered_on=administered_on,
            lot_number=data.get("lot_number"),
            site=data.get("site"),
            administered_by=str(data.get("administered_by") or actor.user_id or ""),
            encounter_id=str(encounter_id) if encounter_id else None,
            notes_enc=data.get("notes"),
        )
        await self.repo.add_vaccination(vaccination)
        await self.session.flush()
        await self.audit.record(
            action="vaccination.recorded",
            entity="vaccination",
            entity_id=vaccination.id,
            patient_id=patient.id,
            actor=actor,
            reason=f"{vaccine.code} dose={dose}",
        )
        await self.session.commit()
        rows = await self.repo.vaccinations(patient_id=patient.id, limit=200)
        return next(row for row in rows if row["id"] == vaccination.id)

    async def due_vaccinations(
        self, *, patient_id: str | None, within_days: int
    ) -> list[dict[str, Any]]:
        patients = [patient_id] if patient_id else await self.repo.vaccinated_patients()
        horizon = utcnow().date() + timedelta(days=within_days)
        today = utcnow().date()
        due: list[dict[str, Any]] = []
        for current in patients:
            for vaccine in await self.repo.vaccines(active_only=True):
                last = await self.repo.last_vaccination(current, vaccine.id)
                if last is None:
                    continue
                if last.dose_number >= vaccine.doses_required:
                    continue
                interval = vaccine.interval_days if vaccine.interval_days is not None else 0
                due_on = last.administered_on + timedelta(days=interval)
                if due_on > horizon:
                    continue
                patient = await self.repo.patient(current)
                due.append(
                    {
                        "patient_id": current,
                        "chart_number": patient.chart_number if patient else None,
                        "last_name": patient.last_name if patient else None,
                        "first_name": patient.first_name if patient else None,
                        "vaccine_id": vaccine.id,
                        "vaccine_code": vaccine.code,
                        "name_key": vaccine.name_key,
                        "last_dose": last.dose_number,
                        "next_dose": last.dose_number + 1,
                        "due_on": due_on,
                        "overdue": due_on < today,
                    }
                )
        return sorted(due, key=lambda row: row["due_on"])

    async def certificate(
        self, *, actor: Actor, patient_id: str
    ) -> tuple[bytes, str]:
        patient = await self.repo.patient(patient_id)
        if patient is None:
            raise AppError(404, "patient.not_found")
        rows = await self.repo.vaccinations(patient_id=patient.id, limit=500)
        certificate = VaccinationCertificate(
            id=new_ulid(),
            patient_id=patient.id,
            kind="VACCINATION",
            issued_at=utcnow(),
            issued_by=actor.user_id or "",
        )
        await self.repo.add_certificate(certificate)
        lines = [
            f"Paziente: {patient.last_name} {patient.first_name}",
            f"Cartella: {patient.chart_number}",
            f"Data di nascita: {patient.birth_date.isoformat() if patient.birth_date else '-'}",
            f"Certificato n. {certificate.id}",
            "",
            "Vaccinazioni registrate:",
        ]
        if not rows:
            lines.append("Nessuna vaccinazione registrata.")
        for row in rows:
            lines.append(
                f"{row['administered_on'].isoformat()} - {row['vaccine_code']} "
                f"({row['name_key']}) dose {row['dose_number']}"
            )
        lines.extend(["", f"Emesso il {utcnow().date().isoformat()}"])
        data = PDF_RENDERER.render(
            title="Certificato vaccinale",
            lines=lines,
            footer="OpenCare",
        )
        await self.audit.record(
            action="vaccination.certificate_issued",
            entity="vaccination_certificate",
            entity_id=certificate.id,
            patient_id=patient.id,
            actor=actor,
            reason=f"vaccinazioni={len(rows)}",
        )
        await self.session.commit()
        return data, certificate.id


__all__ = ["MaternalService"]
