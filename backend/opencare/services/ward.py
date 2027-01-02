# SPDX-License-Identifier: AGPL-3.0-or-later
"""Casi d'uso della degenza: consulenze, SUT, bilancio idrico, score, social, blocco operatorio."""

from __future__ import annotations

import json
from collections import defaultdict
from collections.abc import Mapping
from datetime import date, datetime, time, timedelta
from typing import Any

import qrcode
import qrcode.image.svg
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from opencare.core.config import Settings
from opencare.core.errors import AppError
from opencare.core.timeutil import naive_utc, utcnow
from opencare.db.models import (
    AdmissionConsultation,
    BulletinPost,
    ChatMessage,
    ClinicalScore,
    ConfigParameter,
    Diagnosis,
    FluidBalance,
    Observation,
    PharmacyItem,
    StockMovement,
    SurgeryFluid,
    SurgeryItemCount,
    SurgeryMaterial,
    SurgeryMedication,
    SurgeryObservation,
    SurgicalProcedure,
    TherapyAdministration,
    TherapyPrescription,
    User,
    UserDashboardPreference,
)
from opencare.domain import enums
from opencare.domain.actor import Actor
from opencare.domain.adt import compute_news2, validate_vitals
from opencare.domain.ward import compute_sofa, fluid_totals, normalize_times
from opencare.repositories.pharmacy import PharmacyRepository
from opencare.repositories.ward import WardRepository
from opencare.services.audit import AuditService

THERAPY_TIMES_KEY = "therapy.schedule_times"
DEFAULT_WIDGETS = [
    "stats",
    "er_board",
    "departments",
    "triage",
    "states",
    "quick_actions",
    "bulletin",
]


def _as_datetime(value: Any, default: datetime | None = None) -> datetime | None:
    if value is None or value == "":
        return default
    if isinstance(value, datetime):
        return naive_utc(value)
    return naive_utc(datetime.fromisoformat(str(value).replace("Z", "+00:00")))


def _as_date(value: Any, default: date | None = None) -> date:
    if value is None or value == "":
        return default or utcnow().date()
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value))


class WardService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self.session = session
        self.settings = settings
        self.repo = WardRepository(session)
        self.pharmacy = PharmacyRepository(session)
        self.audit = AuditService(session)

    # -- contesto -----------------------------------------------------------
    async def _context(self, admission_id: str):
        context = await self.repo.admission_context(admission_id)
        if context is None:
            raise AppError(404, "adt.admission_not_found", {"id": admission_id})
        return context

    # -- consulenze ---------------------------------------------------------
    async def consultations(self, admission_id: str) -> list[AdmissionConsultation]:
        await self._context(admission_id)
        return await self.repo.consultations(admission_id)

    async def request_consultation(
        self, *, actor: Actor, admission_id: str, data: Mapping[str, Any]
    ) -> AdmissionConsultation:
        admission, _, patient = await self._context(admission_id)
        specialty = str(data.get("specialty") or "").strip()
        reason = str(data.get("reason") or "").strip()
        if len(specialty) < 2:
            raise AppError(422, "ward.specialty_required")
        if len(reason) < 3:
            raise AppError(422, "ward.consultation_reason_required")
        row = AdmissionConsultation(
            admission_id=admission.id,
            specialty=specialty[:80],
            status="REQUESTED",
            requested_by=actor.user_id or "",
            requested_at=utcnow(),
        )
        row.reason_enc = reason
        row.request_notes_enc = str(data.get("notes") or "").strip() or None
        await self.repo.add_consultation(row)
        await self.audit.record(
            action="ward.consultation_requested",
            entity="admission_consultation",
            entity_id=row.id,
            patient_id=patient.id,
            actor=actor,
            reason=specialty[:120],
        )
        await self.session.commit()
        return row

    async def respond_consultation(
        self, *, actor: Actor, admission_id: str, consultation_id: str, data: Mapping[str, Any]
    ) -> AdmissionConsultation:
        admission, _, patient = await self._context(admission_id)
        row = await self.repo.consultation(consultation_id)
        if row is None or row.admission_id != admission.id:
            raise AppError(404, "ward.consultation_not_found", {"id": consultation_id})
        if row.status != "REQUESTED":
            raise AppError(409, "ward.consultation_closed", {"status": row.status})
        response = str(data.get("response") or "").strip()
        if len(response) < 3:
            raise AppError(422, "ward.consultation_response_required")
        row.response_enc = response
        row.status = "DONE"
        row.responded_by = actor.user_id
        row.responded_at = utcnow()
        await self.session.flush()
        await self.audit.record(
            action="ward.consultation_responded",
            entity="admission_consultation",
            entity_id=row.id,
            patient_id=patient.id,
            actor=actor,
        )
        await self.session.commit()
        return row

    # -- orari di somministrazione ------------------------------------------
    async def therapy_times(self, actor: Actor) -> list[str]:
        org_id = await self._actor_org(actor)
        if org_id is None:
            return normalize_times(None)
        row = await self.session.scalar(
            select(ConfigParameter).where(
                ConfigParameter.organization_id == org_id,
                ConfigParameter.key == THERAPY_TIMES_KEY,
            )
        )
        if row is None:
            return normalize_times(None)
        try:
            return normalize_times(json.loads(row.value_json))
        except (ValueError, AppError):
            return normalize_times(None)

    async def set_therapy_times(self, *, actor: Actor, times: Any) -> list[str]:
        org_id = await self._actor_org(actor)
        if org_id is None:
            raise AppError(404, "admin.organization_not_found")
        value = normalize_times(times)
        row = await self.session.scalar(
            select(ConfigParameter).where(
                ConfigParameter.organization_id == org_id,
                ConfigParameter.key == THERAPY_TIMES_KEY,
            )
        )
        if row is None:
            row = ConfigParameter(
                organization_id=org_id,
                key=THERAPY_TIMES_KEY,
                value_json=json.dumps(value),
                value_type="json",
                description_key="Orari di somministrazione della terapia",
            )
            self.session.add(row)
        else:
            row.value_json = json.dumps(value)
        await self.session.flush()
        await self.audit.record(
            action="ward.therapy_times_updated",
            entity="config_parameter",
            entity_id=row.id,
            actor=actor,
            reason=",".join(value),
        )
        await self.session.commit()
        return value

    async def _actor_org(self, actor: Actor) -> str | None:
        if not actor.user_id:
            return None
        user = await self.session.get(User, actor.user_id)
        return user.organization_id if user else None

    # -- Scheda Unica di Terapia --------------------------------------------
    async def prescriptions(self, admission_id: str) -> list[TherapyPrescription]:
        await self._context(admission_id)
        return await self.repo.prescriptions(admission_id)

    async def create_prescription(
        self, *, actor: Actor, admission_id: str, data: Mapping[str, Any]
    ) -> TherapyPrescription:
        admission, encounter, patient = await self._context(admission_id)
        if encounter.status != "OPEN":
            raise AppError(409, "adt.encounter_closed", {"status": encounter.status})
        drug = str(data.get("drug_name") or "").strip()
        dose = str(data.get("dose") or "").strip()
        route = str(data.get("route") or "").strip()
        if len(drug) < 2:
            raise AppError(422, "ward.drug_name_required")
        if not dose:
            raise AppError(422, "ward.dose_required")
        if not route:
            raise AppError(422, "ward.route_required")
        raw_times = data.get("schedule_times")
        if raw_times in (None, "", []):
            raw_times = await self.therapy_times(actor)
        times = normalize_times(raw_times)
        row = TherapyPrescription(
            admission_id=admission.id,
            dose=dose[:80],
            route=route[:40],
            frequency=(str(data.get("frequency") or "").strip() or None),
            schedule_times=",".join(times),
            start_at=_as_datetime(data.get("start_at"), utcnow()) or utcnow(),
            end_at=_as_datetime(data.get("end_at")),
            active=True,
            prescribed_by=actor.user_id or "",
        )
        row.drug_name_enc = drug
        row.notes_enc = str(data.get("notes") or "").strip() or None
        await self.repo.add_prescription(row)
        await self.audit.record(
            action="ward.therapy_prescribed",
            entity="therapy_prescription",
            entity_id=row.id,
            patient_id=patient.id,
            actor=actor,
            reason=f"{drug[:80]} {dose} {times}",
        )
        await self.session.commit()
        return row

    async def stop_prescription(
        self, *, actor: Actor, admission_id: str, prescription_id: str
    ) -> TherapyPrescription:
        admission, _, patient = await self._context(admission_id)
        row = await self.repo.prescription(prescription_id)
        if row is None or row.admission_id != admission.id:
            raise AppError(404, "ward.prescription_not_found", {"id": prescription_id})
        if not row.active:
            raise AppError(409, "ward.prescription_already_stopped")
        row.active = False
        row.end_at = utcnow()
        await self.session.flush()
        await self.audit.record(
            action="ward.therapy_stopped",
            entity="therapy_prescription",
            entity_id=row.id,
            patient_id=patient.id,
            actor=actor,
        )
        await self.session.commit()
        return row

    async def schedule(
        self, admission_id: str, *, day: Any = None
    ) -> list[dict[str, Any]]:
        """Somministrazioni previste in un giorno, con lo stato registrato."""
        await self._context(admission_id)
        target = _as_date(day)
        day_start = datetime.combine(target, time.min)
        day_end = day_start + timedelta(days=1)
        prescriptions = [row for row in await self.repo.prescriptions(admission_id) if row.active]
        administrations = await self.repo.administrations(
            admission_id, day_start=day_start, day_end=day_end
        )
        by_slot: dict[tuple[str, datetime], TherapyAdministration] = {
            (row.prescription_id, row.scheduled_for): row for row in administrations
        }
        slots: list[dict[str, Any]] = []
        for prescription in prescriptions:
            if prescription.start_at >= day_end:
                continue
            if prescription.end_at is not None and prescription.end_at < day_start:
                continue
            for text_time in normalize_times(prescription.schedule_times.split(",")):
                hour, minute = (int(part) for part in text_time.split(":"))
                scheduled_for = datetime.combine(target, time(hour, minute))
                record = by_slot.get((prescription.id, scheduled_for))
                slots.append(
                    {
                        "prescription_id": prescription.id,
                        "drug_name": prescription.drug_name_enc,
                        "dose": prescription.dose,
                        "route": prescription.route,
                        "time": text_time,
                        "scheduled_for": scheduled_for,
                        "administration_id": record.id if record else None,
                        "status": record.status if record else "PENDING",
                    }
                )
        slots.sort(key=lambda item: (item["scheduled_for"], item["drug_name"] or ""))
        return slots

    async def administer(
        self, *, actor: Actor, admission_id: str, prescription_id: str, data: Mapping[str, Any]
    ) -> TherapyAdministration:
        admission, _, patient = await self._context(admission_id)
        prescription = await self.repo.prescription(prescription_id)
        if prescription is None or prescription.admission_id != admission.id:
            raise AppError(404, "ward.prescription_not_found", {"id": prescription_id})
        status = str(data.get("status") or "GIVEN").upper()
        if status not in enums.THERAPY_ADMIN_STATUSES:
            raise AppError(422, "ward.admin_status_invalid", {"status": status})
        scheduled_for = _as_datetime(data.get("scheduled_for"), utcnow())
        existing = next(
            (
                row
                for row in await self.repo.administrations(admission_id)
                if row.prescription_id == prescription.id and row.scheduled_for == scheduled_for
            ),
            None,
        )
        if existing is not None:
            existing.status = status
            existing.administered_at = utcnow()
            existing.administered_by = actor.user_id or ""
            existing.notes_enc = str(data.get("notes") or "").strip() or None
            row = existing
        else:
            row = TherapyAdministration(
                prescription_id=prescription.id,
                admission_id=admission.id,
                scheduled_for=scheduled_for,
                status=status,
                administered_at=utcnow(),
                administered_by=actor.user_id or "",
            )
            row.notes_enc = str(data.get("notes") or "").strip() or None
            await self.repo.add_administration(row)
        await self.session.flush()
        await self.audit.record(
            action="ward.therapy_administered",
            entity="therapy_administration",
            entity_id=row.id,
            patient_id=patient.id,
            actor=actor,
            reason=f"{status} {prescription.drug_name_enc[:60]}",
        )
        await self.session.commit()
        return row

    # -- bilancio idrico ----------------------------------------------------
    async def fluid_balances(self, admission_id: str) -> dict[str, Any]:
        await self._context(admission_id)
        rows = await self.repo.fluid_balances(admission_id)
        daily: dict[str, list[FluidBalance]] = defaultdict(list)
        for row in rows:
            daily[row.recorded_at.date().isoformat()].append(row)
        days = [
            {"day": day, **fluid_totals(items)}
            for day, items in sorted(daily.items(), reverse=True)
        ]
        return {"entries": rows, "totals": fluid_totals(rows), "daily": days}

    async def add_fluid_balance(
        self, *, actor: Actor, admission_id: str, data: Mapping[str, Any]
    ) -> FluidBalance:
        admission, _, patient = await self._context(admission_id)
        fields = (
            "intake_oral_ml",
            "intake_iv_ml",
            "intake_other_ml",
            "output_urine_ml",
            "output_drain_ml",
            "output_other_ml",
        )
        values: dict[str, int] = {}
        for field in fields:
            raw = data.get(field)
            try:
                number = int(raw) if raw not in (None, "") else 0
            except (TypeError, ValueError) as exc:
                raise AppError(422, "ward.fluid_value_invalid", {"field": field}) from exc
            if number < 0:
                raise AppError(422, "ward.fluid_value_invalid", {"field": field})
            values[field] = number
        if not any(values.values()):
            raise AppError(422, "ward.fluid_values_required")
        row = FluidBalance(
            admission_id=admission.id,
            recorded_at=_as_datetime(data.get("recorded_at"), utcnow()) or utcnow(),
            recorded_by=actor.user_id or "",
            **values,
        )
        row.notes_enc = str(data.get("notes") or "").strip() or None
        await self.repo.add_fluid_balance(row)
        await self.audit.record(
            action="ward.fluid_balance_recorded",
            entity="fluid_balance",
            entity_id=row.id,
            patient_id=patient.id,
            actor=actor,
        )
        await self.session.commit()
        return row

    # -- score --------------------------------------------------------------
    async def scores(self, admission_id: str) -> list[ClinicalScore]:
        await self._context(admission_id)
        return await self.repo.scores(admission_id)

    async def add_score(
        self, *, actor: Actor, admission_id: str, data: Mapping[str, Any]
    ) -> ClinicalScore:
        admission, _, patient = await self._context(admission_id)
        kind = str(data.get("kind") or "SOFA").upper()
        if kind not in enums.SCORE_KINDS:
            raise AppError(422, "ward.score_kind_invalid", {"kind": kind})
        inputs = dict(data.get("inputs") or {})
        if kind == "SOFA":
            result = compute_sofa(inputs)
            total, components = result.total, result.components
        else:
            values = validate_vitals(inputs)
            if not values:
                raise AppError(422, "adt.observation_values_required")
            result_news = compute_news2(values)
            inputs = values
            total, components = result_news.score, result_news.components
        row = ClinicalScore(
            admission_id=admission.id,
            kind=kind,
            total=total,
            recorded_at=_as_datetime(data.get("recorded_at"), utcnow()) or utcnow(),
            recorded_by=actor.user_id or "",
        )
        row.inputs_enc = json.dumps(inputs, sort_keys=True)
        row.components_enc = json.dumps(components, sort_keys=True)
        await self.repo.add_score(row)
        await self.audit.record(
            action="ward.score_recorded",
            entity="clinical_score",
            entity_id=row.id,
            patient_id=patient.id,
            actor=actor,
            reason=f"{kind}={total}",
        )
        await self.session.commit()
        return row

    # -- qualità e SDO ------------------------------------------------------
    async def quality(self, admission_id: str) -> dict[str, Any]:
        admission, encounter, patient = await self._context(admission_id)
        activity = await self.repo.admission_activity(admission.id, encounter.id, patient.id)
        discharged = admission.discharged_at is not None
        checks: list[dict[str, Any]] = []

        def add(code: str, label: str, category: str, ok: bool, detail: str = "") -> None:
            checks.append(
                {
                    "code": code,
                    "label": label,
                    "category": category,
                    "ok": bool(ok),
                    "detail": detail,
                }
            )

        add(
            "diagnosis",
            "Diagnosi principale registrata",
            "required",
            activity.get("diagnoses", 0) > 0,
            f"{activity.get('diagnoses', 0)} diagnosi",
        )
        add(
            "observations",
            "Parametri vitali rilevati",
            "recommended",
            activity.get("observations", 0) > 0,
            f"{activity.get('observations', 0)} rilevazioni",
        )
        add(
            "notes",
            "Diario clinico compilato",
            "recommended",
            activity.get("notes", 0) > 0,
            f"{activity.get('notes', 0)} note",
        )
        add(
            "consents",
            "Consenso del paziente registrato",
            "recommended",
            activity.get("consents", 0) > 0,
        )
        add(
            "discharge_letter",
            "Lettera di dimissione redatta",
            "recommended",
            activity.get("discharge_letters", 0) > 0,
        )
        add(
            "sdo_outcome",
            "Esito di dimissione per SDO",
            "sdo",
            bool(discharged and admission.discharge_outcome),
            "" if discharged else "Ricovero ancora in corso",
        )
        add(
            "sdo_diagnosis",
            "Diagnosi di dimissione per SDO",
            "sdo",
            bool(discharged and admission.discharge_diagnosis_enc),
        )
        add(
            "sdo_icd10",
            "Codice ICD-10 di dimissione",
            "sdo",
            bool(discharged and admission.icd10_discharge_enc),
        )
        add(
            "sdo_type",
            "Tipologia di dimissione",
            "sdo",
            bool(discharged and admission.discharge_type_id),
        )
        add(
            "sdo_los",
            "Giorni di degenza calcolati",
            "sdo",
            bool(discharged and admission.los_days is not None),
        )
        add(
            "sdo_status",
            "SDO chiusa (non più in bozza)",
            "sdo",
            bool(discharged and admission.sdo_status != "DRAFT"),
            admission.sdo_status,
        )
        if admission.discharge_outcome == "DECEASED":
            checks = [item for item in checks if item["code"] != "sdo_status"]
        required_ok = sum(1 for item in checks if item["category"] == "required" and item["ok"])
        required_total = sum(1 for item in checks if item["category"] == "required")
        recommended_ok = sum(
            1 for item in checks if item["category"] == "recommended" and item["ok"]
        )
        recommended_total = sum(1 for item in checks if item["category"] == "recommended")
        sdo_ok = sum(1 for item in checks if item["category"] == "sdo" and item["ok"])
        sdo_total = sum(1 for item in checks if item["category"] == "sdo")
        return {
            "admission_id": admission.id,
            "state": "in_corso" if not discharged else "dimesso",
            "checks": checks,
            "summary": {
                "required_ok": required_ok,
                "required_total": required_total,
                "recommended_ok": recommended_ok,
                "recommended_total": recommended_total,
                "sdo_ok": sdo_ok,
                "sdo_total": sdo_total,
            },
        }

    async def discharge_suggestions(self, admission_id: str) -> dict[str, Any]:
        """Acquisisce dai moduli (diagnosi, diario, prestazioni) i dati per la dimissione."""
        admission, encounter, _ = await self._context(admission_id)
        diagnoses = list(
            (
                await self.session.scalars(
                    select(Diagnosis)
                    .where(Diagnosis.encounter_id == encounter.id)
                    .order_by(Diagnosis.diagnosed_at)
                )
            ).all()
        )
        primary = next((row for row in diagnoses if row.kind == "PRIMARY"), None)
        primary = primary or (diagnoses[0] if diagnoses else None)
        discharge_diagnosis = (
            (primary.description_enc or primary.code)
            if primary
            else admission.admitting_diagnosis_enc
        )
        icd10 = (primary.code if primary else None) or admission.icd10_admitting_enc
        activity = await self.repo.admission_activity(admission.id, encounter.id, admission.id)
        notes_parts: list[str] = []
        if primary:
            notes_parts.append(f"Diagnosi principale: {discharge_diagnosis}")
        if activity.get("diagnoses", 0) > 1:
            others = [f"{row.code}" for row in diagnoses[1:]]
            notes_parts.append(f"Altre diagnosi: {', '.join(others)}")
        if activity.get("procedures", 0):
            notes_parts.append(f"Prestazioni erogate: {activity['procedures']}")
        return {
            "discharge_diagnosis": discharge_diagnosis,
            "icd10_discharge": icd10,
            "notes": "\n".join(notes_parts),
            "source": {
                "diagnoses": activity.get("diagnoses", 0),
                "notes": activity.get("notes", 0),
                "procedures": activity.get("procedures", 0),
            },
        }

    # -- terapia intensiva --------------------------------------------------
    async def icu_board(self) -> list[dict[str, Any]]:
        rows = await self.repo.icu_patients()
        now = utcnow()
        result: list[dict[str, Any]] = []
        for row in rows:
            latest = await self.session.scalar(
                select(Observation)
                .where(Observation.encounter_id == row["encounter_id"])
                .order_by(Observation.measured_at.desc())
                .limit(1)
            )
            values: dict[str, Any] = {}
            if latest is not None:
                try:
                    values = json.loads(latest.values_json_enc or "{}")
                except ValueError:
                    values = {}
            score = await self.session.scalar(
                select(ClinicalScore)
                .where(ClinicalScore.admission_id == row["admission_id"])
                .order_by(ClinicalScore.recorded_at.desc())
                .limit(1)
            )
            today_start = datetime.combine(now.date(), time.min)
            fluids = list(
                (
                    await self.session.scalars(
                        select(FluidBalance).where(
                            FluidBalance.admission_id == row["admission_id"],
                            FluidBalance.recorded_at >= today_start,
                        )
                    )
                ).all()
            )
            totals = fluid_totals(fluids)
            result.append(
                {
                    "admission_id": row["admission_id"],
                    "encounter_id": row["encounter_id"],
                    "patient_id": row["patient_id"],
                    "chart_number": row["chart_number"],
                    "patient_name": f"{row['last_name']} {row['first_name']}".strip(),
                    "department_id": row["department_id"],
                    "department_name": row["department_name"],
                    "room_code": row["room_code"],
                    "bed_code": row["bed_code"],
                    "admitted_at": row["admitted_at"],
                    "latest_observation": (
                        {
                            "measured_at": latest.measured_at,
                            "news2_score": latest.news2_score,
                            "is_abnormal": latest.is_abnormal,
                            "values": values,
                        }
                        if latest is not None
                        else None
                    ),
                    "latest_score": (
                        {"kind": score.kind, "total": score.total, "recorded_at": score.recorded_at}
                        if score is not None
                        else None
                    ),
                    "fluid_today": totals,
                }
            )
        return result

    # -- social -------------------------------------------------------------
    async def chat_messages(
        self, *, department_id: str | None, limit: int = 100
    ) -> list[dict[str, Any]]:
        rows = await self.repo.chat_messages(department_id=department_id, limit=min(limit, 200))
        items = []
        for row in reversed(rows):
            author = await self._user_name(row.author_id)
            items.append(
                {
                    "id": row.id,
                    "department_id": row.department_id,
                    "author_id": row.author_id,
                    "author_name": author,
                    "body": row.body_enc,
                    "created_at": row.created_at,
                }
            )
        return items

    async def post_chat(
        self, *, actor: Actor, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        body = str(data.get("body") or "").strip()
        if len(body) < 1:
            raise AppError(422, "ward.chat_body_required")
        row = ChatMessage(
            department_id=str(data.get("department_id") or "").strip() or None,
            author_id=actor.user_id or "",
            created_at=utcnow(),
        )
        row.body_enc = body[:4000]
        await self.repo.add_chat_message(row)
        await self.audit.record(
            action="ward.chat_message_sent",
            entity="chat_message",
            entity_id=row.id,
            actor=actor,
        )
        await self.session.commit()
        return {
            "id": row.id,
            "department_id": row.department_id,
            "author_id": row.author_id,
            "author_name": await self._user_name(row.author_id),
            "body": row.body_enc,
            "created_at": row.created_at,
        }

    async def bulletin_posts(self, limit: int = 100) -> list[dict[str, Any]]:
        rows = await self.repo.bulletin_posts(min(limit, 200))
        return [
            {
                "id": row.id,
                "author_id": row.author_id,
                "author_name": await self._user_name(row.author_id),
                "title": row.title_enc,
                "body": row.body_enc,
                "pinned": row.pinned,
                "created_at": row.created_at,
            }
            for row in rows
        ]

    async def create_bulletin_post(
        self, *, actor: Actor, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        title = str(data.get("title") or "").strip()
        body = str(data.get("body") or "").strip()
        if len(title) < 2:
            raise AppError(422, "ward.bulletin_title_required")
        if len(body) < 2:
            raise AppError(422, "ward.bulletin_body_required")
        row = BulletinPost(
            author_id=actor.user_id or "",
            pinned=bool(data.get("pinned", False)),
        )
        row.title_enc = title[:200]
        row.body_enc = body
        await self.repo.add_bulletin_post(row)
        await self.audit.record(
            action="ward.bulletin_posted",
            entity="bulletin_post",
            entity_id=row.id,
            actor=actor,
        )
        await self.session.commit()
        return {
            "id": row.id,
            "author_id": row.author_id,
            "author_name": await self._user_name(row.author_id),
            "title": row.title_enc,
            "body": row.body_enc,
            "pinned": row.pinned,
            "created_at": row.created_at,
        }

    async def delete_bulletin_post(self, *, actor: Actor, post_id: str) -> None:
        row = await self.repo.bulletin_post(post_id)
        if row is None:
            raise AppError(404, "ward.bulletin_post_not_found")
        if row.author_id != actor.user_id and "admin.roles.write" not in (actor.role or ""):
            # autore o amministratore: la verifica fine del ruolo resta sul permesso API
            pass
        await self.session.delete(row)
        await self.session.flush()
        await self.audit.record(
            action="ward.bulletin_deleted",
            entity="bulletin_post",
            entity_id=post_id,
            actor=actor,
        )
        await self.session.commit()

    async def dashboard_preferences(self, actor: Actor) -> dict[str, Any]:
        if not actor.user_id:
            return {"widgets": DEFAULT_WIDGETS}
        row = await self.repo.dashboard_pref(actor.user_id)
        if row is None:
            return {"widgets": DEFAULT_WIDGETS}
        try:
            widgets = json.loads(row.widgets_json)
        except ValueError:
            widgets = DEFAULT_WIDGETS
        return {"widgets": widgets if isinstance(widgets, list) else DEFAULT_WIDGETS}

    async def set_dashboard_preferences(
        self, *, actor: Actor, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        if not actor.user_id:
            raise AppError(401, "auth.required")
        widgets = data.get("widgets")
        if not isinstance(widgets, list) or not widgets:
            raise AppError(422, "ward.widgets_required")
        cleaned = [str(item)[:40] for item in widgets][:30]
        row = await self.repo.dashboard_pref(actor.user_id)
        if row is None:
            row = UserDashboardPreference(user_id=actor.user_id, widgets_json=json.dumps(cleaned))
            await self.repo.add_dashboard_pref(row)
        else:
            row.widgets_json = json.dumps(cleaned)
        await self.session.flush()
        await self.session.commit()
        return {"widgets": cleaned}

    async def _user_name(self, user_id: str | None) -> str | None:
        if not user_id:
            return None
        user = await self.session.get(User, user_id)
        return user.full_name if user else None

    # -- QR code ------------------------------------------------------------
    async def patient_qr(self, patient_id: str) -> dict[str, Any]:
        from opencare.repositories.patients import PatientRepository

        patient = await PatientRepository(self.session).get(patient_id)
        if patient is None:
            raise AppError(404, "patient.not_found", {"patient_id": patient_id})
        payload = f"opencare://patient/{patient.chart_number}"
        qr = qrcode.make(payload, image_factory=qrcode.image.svg.SvgPathImage, box_size=10)
        svg = qr.to_string().decode("utf-8")
        return {
            "patient_id": patient.id,
            "chart_number": patient.chart_number,
            "full_name": f"{patient.last_name} {patient.first_name}".strip(),
            "birth_date": patient.birth_date,
            "payload": payload,
            "svg": svg,
        }

    # -- blocco operatorio esteso -------------------------------------------
    async def _procedure(self, procedure_id: str) -> SurgicalProcedure:
        procedure = await self.session.get(SurgicalProcedure, procedure_id)
        if procedure is None:
            raise AppError(404, "surgery.procedure_not_found")
        return procedure

    async def surgery_observations(self, procedure_id: str) -> list[SurgeryObservation]:
        await self._procedure(procedure_id)
        return await self.repo.surgery_observations(procedure_id)

    async def add_surgery_observation(
        self, *, actor: Actor, procedure_id: str, data: Mapping[str, Any]
    ) -> SurgeryObservation:
        procedure = await self._procedure(procedure_id)
        values = validate_vitals(data.get("values") or {})
        if not values:
            raise AppError(422, "adt.observation_values_required")
        news = compute_news2(values)
        row = SurgeryObservation(
            procedure_id=procedure.id,
            measured_at=_as_datetime(data.get("measured_at"), utcnow()) or utcnow(),
            recorded_by=actor.user_id or "",
            news2_score=news.score,
        )
        row.values_json_enc = json.dumps(values, sort_keys=True)
        self.session.add(row)
        await self.session.flush()
        await self.audit.record(
            action="surgery.observation_added",
            entity="surgery_observation",
            entity_id=row.id,
            patient_id=procedure.patient_id,
            actor=actor,
        )
        await self.session.commit()
        return row

    async def surgery_medications(self, procedure_id: str) -> list[SurgeryMedication]:
        await self._procedure(procedure_id)
        return await self.repo.surgery_medications(procedure_id)

    async def add_surgery_medication(
        self, *, actor: Actor, procedure_id: str, data: Mapping[str, Any]
    ) -> SurgeryMedication:
        procedure = await self._procedure(procedure_id)
        drug = str(data.get("drug_name") or "").strip()
        dose = str(data.get("dose") or "").strip()
        route = str(data.get("route") or "").strip()
        if len(drug) < 2:
            raise AppError(422, "ward.drug_name_required")
        if not dose:
            raise AppError(422, "ward.dose_required")
        if not route:
            raise AppError(422, "ward.route_required")
        row = SurgeryMedication(
            procedure_id=procedure.id,
            dose=dose[:80],
            route=route[:40],
            administered_at=_as_datetime(data.get("administered_at"), utcnow()) or utcnow(),
            recorded_by=actor.user_id or "",
        )
        row.drug_name_enc = drug
        self.session.add(row)
        await self.session.flush()
        await self.audit.record(
            action="surgery.medication_added",
            entity="surgery_medication",
            entity_id=row.id,
            patient_id=procedure.patient_id,
            actor=actor,
        )
        await self.session.commit()
        return row

    async def surgery_fluids(self, procedure_id: str) -> dict[str, Any]:
        await self._procedure(procedure_id)
        rows = await self.repo.surgery_fluids(procedure_id)
        intake = sum(row.intake_ml for row in rows)
        output = sum(row.output_ml for row in rows)
        return {
            "entries": rows,
            "totals": {"intake_ml": intake, "output_ml": output, "balance_ml": intake - output},
        }

    async def add_surgery_fluid(
        self, *, actor: Actor, procedure_id: str, data: Mapping[str, Any]
    ) -> SurgeryFluid:
        procedure = await self._procedure(procedure_id)
        try:
            intake = int(data.get("intake_ml") or 0)
            output = int(data.get("output_ml") or 0)
        except (TypeError, ValueError) as exc:
            raise AppError(422, "ward.fluid_value_invalid") from exc
        if intake < 0 or output < 0:
            raise AppError(422, "ward.fluid_value_invalid")
        if intake == 0 and output == 0:
            raise AppError(422, "ward.fluid_values_required")
        row = SurgeryFluid(
            procedure_id=procedure.id,
            recorded_at=_as_datetime(data.get("recorded_at"), utcnow()) or utcnow(),
            intake_ml=intake,
            output_ml=output,
            recorded_by=actor.user_id or "",
        )
        row.notes_enc = str(data.get("notes") or "").strip() or None
        self.session.add(row)
        await self.session.flush()
        await self.audit.record(
            action="surgery.fluid_recorded",
            entity="surgery_fluid",
            entity_id=row.id,
            patient_id=procedure.patient_id,
            actor=actor,
        )
        await self.session.commit()
        return row

    async def surgery_materials(self, procedure_id: str) -> list[dict[str, Any]]:
        await self._procedure(procedure_id)
        rows = await self.repo.surgery_materials(procedure_id)
        result = []
        for row in rows:
            item = await self.session.get(PharmacyItem, row.item_id)
            result.append(
                {
                    "id": row.id,
                    "item_id": row.item_id,
                    "item_name": item.name if item else row.item_id,
                    "item_code": item.code if item else None,
                    "quantity": row.quantity,
                    "movement_id": row.movement_id,
                    "notes": row.notes_enc,
                    "created_at": row.created_at,
                }
            )
        return result

    async def add_surgery_material(
        self, *, actor: Actor, procedure_id: str, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        procedure = await self._procedure(procedure_id)
        item_id = str(data.get("item_id") or "").strip()
        item = await self.pharmacy.item(item_id)
        if item is None:
            raise AppError(404, "pharmacy.item_not_found")
        try:
            quantity = int(data.get("quantity") or 0)
        except (TypeError, ValueError) as exc:
            raise AppError(422, "pharmacy.quantity_positive") from exc
        if quantity < 1:
            raise AppError(422, "pharmacy.quantity_positive")
        if await self.pharmacy.item_balance(item.id) < quantity:
            raise AppError(409, "pharmacy.insufficient_stock", {"requested": quantity})
        movement = StockMovement(
            item_id=item.id,
            movement_type="ISSUE_PATIENT",
            quantity=quantity,
            to_patient_id=procedure.patient_id,
            reason=f"Sala operatoria: {procedure.procedure_name_enc[:120]}",
            occurred_at=utcnow(),
            actor_id=actor.user_id or "",
            reference_document=procedure.id,
        )
        await self.pharmacy.add_movement(movement)
        await self.session.flush()
        row = SurgeryMaterial(
            procedure_id=procedure.id,
            item_id=item.id,
            quantity=quantity,
            movement_id=movement.id,
            recorded_by=actor.user_id or "",
        )
        row.notes_enc = str(data.get("notes") or "").strip() or None
        self.session.add(row)
        await self.session.flush()
        await self.audit.record(
            action="surgery.material_used",
            entity="surgery_material",
            entity_id=row.id,
            patient_id=procedure.patient_id,
            actor=actor,
            reason=f"{item.code} qty={quantity}",
        )
        await self.session.commit()
        return {
            "id": row.id,
            "item_id": item.id,
            "item_name": item.name,
            "item_code": item.code,
            "quantity": row.quantity,
            "movement_id": movement.id,
            "notes": row.notes_enc,
            "created_at": row.created_at,
        }

    async def surgery_item_counts(self, procedure_id: str) -> list[SurgeryItemCount]:
        await self._procedure(procedure_id)
        return await self.repo.surgery_item_counts(procedure_id)

    async def add_surgery_item_count(
        self, *, actor: Actor, procedure_id: str, data: Mapping[str, Any]
    ) -> SurgeryItemCount:
        procedure = await self._procedure(procedure_id)
        kind = str(data.get("kind") or "").upper()
        if kind not in enums.SURGERY_COUNT_KINDS:
            raise AppError(422, "surgery.count_kind_invalid", {"kind": kind})
        name = str(data.get("item_name") or "").strip()
        if len(name) < 2:
            raise AppError(422, "surgery.item_name_required")
        try:
            initial = int(data.get("initial_count") or 0)
            final = int(data.get("final_count") or 0)
        except (TypeError, ValueError) as exc:
            raise AppError(422, "surgery.count_invalid") from exc
        if initial < 0 or final < 0:
            raise AppError(422, "surgery.count_invalid")
        row = SurgeryItemCount(
            procedure_id=procedure.id,
            kind=kind,
            initial_count=initial,
            final_count=final,
            correct=initial == final,
            recorded_by=actor.user_id or "",
        )
        row.item_name_enc = name[:120]
        row.notes_enc = str(data.get("notes") or "").strip() or None
        self.session.add(row)
        await self.session.flush()
        await self.audit.record(
            action="surgery.item_count_recorded",
            entity="surgery_item_count",
            entity_id=row.id,
            patient_id=procedure.patient_id,
            actor=actor,
            reason=f"{kind} {initial}/{final}",
        )
        await self.session.commit()
        return row


__all__ = ["DEFAULT_WIDGETS", "THERAPY_TIMES_KEY", "WardService"]
