# SPDX-License-Identifier: AGPL-3.0-or-later
"""Casi d'uso ADT: ricoveri, letti, trasferimenti, dimissioni e cartella.

Regole applicate qui (ADR-03):

- un solo ricovero attivo per paziente e un solo assegnatario per letto;
- letto occupato/bloccato rifiutato con 409, appartenenza del letto al reparto
  verificata;
- coerenza tra ricovero, incontro e proiezione ``patient_status``;
- dimissione con giorni di degenza calcolati, SDO in bozza e letto liberato;
- annullamento della dimissione entro una finestra breve, tracciato;
- diario clinico append-only con rettifiche collegate.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from opencare.core.config import Settings
from opencare.core.errors import AppError
from opencare.core.timeutil import utcnow
from opencare.db.models import (
    Admission,
    Bed,
    BedAssignment,
    ClinicalNote,
    Department,
    Diagnosis,
    DischargeType,
    Encounter,
    ErAccess,
    Intervention,
    NursingHandover,
    Observation,
    Patient,
    PatientStatus,
    PatientStatusHistory,
    Room,
    Transfer,
)
from opencare.domain import enums
from opencare.domain.actor import Actor
from opencare.domain.adt import (
    admission_state,
    bed_must_be_free,
    check_admission_transition,
    compute_news2,
    length_of_stay,
    normalize_coding_system,
    sdo_status_for,
    validate_discharge,
    validate_vitals,
)
from opencare.repositories.adt import (
    AdmissionRepository,
    BedRepository,
    ClinicalRepository,
    DischargeTypeRepository,
    EncounterRepository,
)
from opencare.repositories.patients import PatientRepository
from opencare.repositories.users import UserRepository
from opencare.services.audit import AuditService


@dataclass(frozen=True)
class BedOccupancy:
    admission_id: str
    patient_id: str
    chart_number: str
    full_name: str
    sex: str
    admitted_at: datetime
    responsible_doctor_id: str | None = None


@dataclass(frozen=True)
class BedView:
    id: str
    code: str
    status: str
    isolation_capable: bool
    block_reason: str | None = None
    occupancy: BedOccupancy | None = None


@dataclass(frozen=True)
class RoomView:
    id: str
    code: str
    name: str
    beds: list[BedView] = field(default_factory=list)


@dataclass(frozen=True)
class DepartmentBoard:
    id: str
    code: str
    name: str
    kind: str
    rooms: list[RoomView] = field(default_factory=list)

    @property
    def beds(self) -> list[BedView]:
        return [bed for room in self.rooms for bed in room.beds]

    @property
    def occupied(self) -> int:
        return sum(1 for bed in self.beds if bed.occupancy is not None)

    @property
    def blocked(self) -> int:
        return sum(1 for bed in self.beds if bed.status == "BLOCKED")

    @property
    def available(self) -> int:
        return sum(1 for bed in self.beds if bed.occupancy is None and bed.status == "FREE")


@dataclass(frozen=True)
class AdmissionDetail:
    admission: Admission
    encounter: Encounter
    patient: Patient
    bed: Bed | None = None
    room: Room | None = None
    department: Department | None = None
    transfers: list[Transfer] = field(default_factory=list)
    diagnoses: list[Diagnosis] = field(default_factory=list)
    interventions: list[Intervention] = field(default_factory=list)

    @property
    def state(self) -> str:
        if self.admission.discharge_outcome == "DECEASED":
            return "DECEASED"
        return admission_state(
            admitted_at=self.admission.admitted_at,
            discharged_at=self.admission.discharged_at,
        )


class AdtService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self.session = session
        self.settings = settings
        self.beds = BedRepository(session)
        self.admissions = AdmissionRepository(session)
        self.encounters = EncounterRepository(session)
        self.discharge_types = DischargeTypeRepository(session)
        self.clinical = ClinicalRepository(session)
        self.patients = PatientRepository(session)
        self.users = UserRepository(session)
        self.audit = AuditService(session)

    # -- mappa letti ------------------------------------------------------
    async def board(self) -> list[DepartmentBoard]:
        rows = await self.beds.board_rows()
        departments: dict[str, dict[str, Any]] = {}
        rooms: dict[str, dict[str, Any]] = {}
        beds: dict[str, BedView] = {}

        for row in rows:
            department_id = row["department_id"]
            departments.setdefault(
                department_id,
                {
                    "id": department_id,
                    "code": row["department_code"],
                    "name": row["department_name"],
                    "kind": row["department_kind"],
                    "room_ids": [],
                },
            )
            room_id = row["room_id"]
            if room_id and room_id not in rooms:
                rooms[room_id] = {
                    "id": room_id,
                    "code": row["room_code"],
                    "name": row["room_name"],
                    "beds": [],
                }
                departments[department_id]["room_ids"].append(room_id)
            bed_id = row["bed_id"]
            if bed_id and bed_id not in beds:
                occupancy = None
                if row["admission_id"]:
                    occupancy = BedOccupancy(
                        admission_id=row["admission_id"],
                        patient_id=row["patient_id"],
                        chart_number=row["chart_number"],
                        full_name=f"{row['last_name']} {row['first_name']}".strip(),
                        sex=row["sex"],
                        admitted_at=row["admitted_at"],
                        responsible_doctor_id=row["responsible_doctor_id"],
                    )
                beds[bed_id] = BedView(
                    id=bed_id,
                    code=row["bed_code"],
                    status=row["bed_status"],
                    isolation_capable=bool(row["isolation_capable"]),
                    block_reason=row["block_reason"],
                    occupancy=occupancy,
                )
                rooms[room_id]["beds"].append(beds[bed_id])

        return [
            DepartmentBoard(
                id=item["id"],
                code=item["code"],
                name=item["name"],
                kind=item["kind"],
                rooms=[
                    RoomView(
                        id=rooms[room_id]["id"],
                        code=rooms[room_id]["code"],
                        name=rooms[room_id]["name"],
                        beds=rooms[room_id]["beds"],
                    )
                    for room_id in item["room_ids"]
                ],
            )
            for item in departments.values()
        ]

    async def department_beds(self, department_id: str) -> DepartmentBoard:
        department = await self.beds.get_department(department_id)
        if department is None:
            raise AppError(404, "adt.department_not_found", {"id": department_id})
        for item in await self.board():
            if item.id == department_id:
                return item
        return DepartmentBoard(
            id=department.id, code=department.code, name=department.name, kind=department.kind
        )

    async def bed_history(self, bed_id: str) -> list[dict]:
        await self._bed_or_404(bed_id)
        return await self.beds.bed_history(bed_id)

    async def block_bed(self, *, actor: Actor, bed_id: str, reason: str) -> Bed:
        bed = await self._bed_or_404(bed_id)
        if len(reason.strip()) < 5:
            raise AppError(422, "adt.bed_block_reason_too_short", {"min_length": 5})
        if await self.beds.open_assignment_for_bed(bed.id) is not None or bed.status == "OCCUPIED":
            raise AppError(409, "adt.bed_occupied")
        if bed.status == "BLOCKED":
            raise AppError(409, "adt.bed_already_blocked")
        bed.status = "BLOCKED"
        bed.block_reason = reason.strip()
        bed.blocked_at = utcnow()
        bed.blocked_by = actor.user_id
        await self.session.flush()
        await self.audit.record(
            action="adt.bed_blocked",
            entity="bed",
            entity_id=bed.id,
            actor=actor,
            reason=reason.strip()[:200],
        )
        await self.session.commit()
        return bed

    async def unblock_bed(self, *, actor: Actor, bed_id: str) -> Bed:
        bed = await self._bed_or_404(bed_id)
        if bed.status != "BLOCKED":
            raise AppError(409, "adt.bed_not_blocked")
        bed.status = "FREE"
        bed.block_reason = None
        bed.blocked_at = None
        bed.blocked_by = None
        await self.session.flush()
        await self.audit.record(
            action="adt.bed_unblocked", entity="bed", entity_id=bed.id, actor=actor
        )
        await self.session.commit()
        return bed

    async def list_discharge_types(self) -> list[DischargeType]:
        return await self.discharge_types.list_active()

    # -- ricoveri ---------------------------------------------------------
    async def create_admission(self, *, actor: Actor, data: Mapping[str, Any]) -> AdmissionDetail:
        patient = await self._patient_or_404(str(data.get("patient_id") or ""))
        if patient.status != "ACTIVE":
            raise AppError(409, "patient.record_not_editable", {"status": patient.status})
        if await self.admissions.active_for_patient(patient.id) is not None:
            raise AppError(409, "adt.patient_already_admitted")

        admission_type = str(data.get("admission_type") or "ORDINARY").upper()
        if admission_type not in enums.ADMISSION_TYPES:
            raise AppError(422, "adt.admission_type_invalid", {"type": admission_type})
        source = str(
            data.get("admission_source") or ("ER" if admission_type == "FROM_ER" else "DIRECT")
        ).upper()
        if source not in enums.ADMISSION_SOURCES:
            raise AppError(422, "adt.admission_source_invalid", {"source": source})
        er_access_id = str(data.get("er_access_id") or "").strip() or None
        if admission_type == "FROM_ER" and not er_access_id:
            raise AppError(422, "adt.er_access_required")
        if er_access_id:
            er_access = await self.session.get(ErAccess, er_access_id)
            if er_access is None:
                raise AppError(404, "er.access_not_found", {"id": er_access_id})
            if er_access.patient_id != patient.id:
                raise AppError(409, "er.access_patient_mismatch")
            if er_access.closed_at is not None:
                raise AppError(409, "er.access_closed")

        department = await self.beds.get_department(str(data.get("department_id") or ""))
        if department is None or not department.active:
            raise AppError(404, "adt.department_not_found")

        responsible = str(data.get("responsible_doctor_id") or "").strip() or actor.user_id
        now = utcnow()
        encounter = Encounter(
            patient_id=patient.id,
            type="INPATIENT",
            status="OPEN",
            department_id=department.id,
            primary_clinician_id=responsible,
            started_at=now,
            created_by=actor.user_id or "",
        )
        await self.encounters.add(encounter)
        admission = Admission(
            encounter_id=encounter.id,
            admission_type=admission_type,
            admission_source=source,
            er_access_id=er_access_id,
            responsible_doctor_id=responsible,
            admitted_at=now,
            sdo_status="DRAFT",
            created_by=actor.user_id or "",
        )
        admission.admitting_diagnosis_enc = _text(data.get("admitting_diagnosis"))
        admission.icd10_admitting_enc = _text(data.get("icd10_admitting"))
        await self.admissions.add(admission)

        bed: Bed | None = None
        room: Room | None = None
        if data.get("bed_id"):
            bed, room = await self._assignable_bed(
                bed_id=str(data["bed_id"]), department_id=department.id
            )
            await self.admissions.add_assignment(
                BedAssignment(
                    admission_id=admission.id,
                    bed_id=bed.id,
                    from_at=now,
                    assigned_by=actor.user_id,
                )
            )
            bed.status = "OCCUPIED"

        await self._project_status(
            patient_id=patient.id,
            location="ADMITTED",
            condition="OBSERVATION",
            department_id=department.id,
            room_id=room.id if room else None,
            bed_id=bed.id if bed else None,
            source_event="admission.created",
            actor=actor,
            encounter_id=encounter.id,
        )
        await self.audit.record(
            action="adt.admission_created",
            entity="admission",
            entity_id=admission.id,
            patient_id=patient.id,
            actor=actor,
            reason=f"type={admission_type} department={department.code}",
        )
        await self.session.commit()
        return self._detail(admission, encounter, patient, bed, room, department, [], [], [])

    async def list_admissions(
        self,
        *,
        department_id: str | None = None,
        active_only: bool = False,
        patient_id: str | None = None,
        cursor: str | None = None,
        limit: int = 25,
    ) -> list[tuple[Admission, Encounter, Patient, Bed | None, str | None]]:
        rows = await self.admissions.list(
            department_id=department_id,
            active_only=active_only,
            patient_id=patient_id,
            cursor=cursor,
            limit=min(limit, 100),
        )
        departments: dict[str, str | None] = {}
        result: list[tuple[Admission, Encounter, Patient, Bed | None, str | None]] = []
        for admission, encounter, patient in rows:
            current = await self.admissions.current_assignment(admission.id)
            bed = await self.beds.get(current.bed_id) if current else None
            department_name = None
            if encounter.department_id:
                if encounter.department_id not in departments:
                    department = await self.beds.get_department(encounter.department_id)
                    departments[encounter.department_id] = department.name if department else None
                department_name = departments[encounter.department_id]
            result.append((admission, encounter, patient, bed, department_name))
        return result

    async def detail(self, *, actor: Actor, admission_id: str) -> AdmissionDetail:
        admission, encounter, patient = await self._context_or_404(admission_id)
        detail = await self._detail_for(admission, encounter, patient)
        await self.audit.record(
            action="adt.admission_viewed",
            entity="admission",
            entity_id=admission.id,
            patient_id=patient.id,
            actor=actor,
        )
        await self.session.commit()
        return detail

    async def transfer(
        self, *, actor: Actor, admission_id: str, data: Mapping[str, Any]
    ) -> AdmissionDetail:
        admission, encounter, patient = await self._context_or_404(admission_id)
        self._ensure_active(admission)
        reason = str(data.get("reason") or "").strip()
        if len(reason) < 10:
            raise AppError(422, "adt.transfer_reason_too_short", {"min_length": 10})
        department = await self.beds.get_department(str(data.get("to_department_id") or ""))
        if department is None or not department.active:
            raise AppError(404, "adt.department_not_found")

        now = utcnow()
        current = await self.admissions.current_assignment(admission.id)
        from_bed_id = current.bed_id if current else None
        from_department_id = encounter.department_id
        new_bed: Bed | None = None
        new_room: Room | None = None

        if data.get("to_bed_id"):
            new_bed, new_room = await self._assignable_bed(
                bed_id=str(data["to_bed_id"]), department_id=department.id
            )
            if current is not None and current.bed_id == new_bed.id:
                raise AppError(409, "adt.bed_already_assigned")

        if current is not None:
            current.to_at = now
            await self._set_bed_status(current.bed_id, "FREE")
        if new_bed is not None:
            await self.admissions.add_assignment(
                BedAssignment(
                    admission_id=admission.id,
                    bed_id=new_bed.id,
                    from_at=now,
                    assigned_by=actor.user_id,
                )
            )
            new_bed.status = "OCCUPIED"

        encounter.department_id = department.id
        await self.admissions.add_transfer(
            Transfer(
                admission_id=admission.id,
                from_department_id=from_department_id,
                to_department_id=department.id,
                from_bed_id=from_bed_id,
                to_bed_id=new_bed.id if new_bed else None,
                occurred_at=now,
                reason=reason,
                approved_by=actor.user_id,
                created_by=actor.user_id,
                created_at=now,
            )
        )
        await self._project_status(
            patient_id=patient.id,
            location="ADMITTED",
            condition="OBSERVATION",
            department_id=department.id,
            room_id=new_room.id if new_room else None,
            bed_id=new_bed.id if new_bed else None,
            source_event="admission.transferred",
            actor=actor,
            encounter_id=encounter.id,
        )
        await self.audit.record(
            action="adt.admission_transferred",
            entity="admission",
            entity_id=admission.id,
            patient_id=patient.id,
            actor=actor,
            reason=f"to={department.code}: {reason[:160]}",
        )
        await self.session.commit()
        return await self._detail_for(admission, encounter, patient)

    async def discharge(
        self, *, actor: Actor, admission_id: str, data: Mapping[str, Any]
    ) -> AdmissionDetail:
        admission, encounter, patient = await self._context_or_404(admission_id)
        if admission.discharged_at is not None:
            raise AppError(409, "adt.admission_already_discharged")
        self._ensure_active(admission)

        outcome = str(data.get("discharge_outcome") or "HOME").upper()
        icd10 = _text(data.get("icd10_discharge"))
        validate_discharge(outcome=outcome, icd10=icd10)
        check_admission_transition("ACTIVE", "DECEASED" if outcome == "DECEASED" else "DISCHARGED")

        discharge_type = None
        if data.get("discharge_type_id"):
            discharge_type = await self.discharge_types.get(str(data["discharge_type_id"]))
            if discharge_type is None:
                raise AppError(404, "adt.discharge_type_not_found")

        now = utcnow()
        admission.discharged_at = now
        admission.discharge_outcome = outcome
        admission.discharge_type_id = discharge_type.id if discharge_type else None
        admission.discharge_diagnosis_enc = _text(data.get("discharge_diagnosis"))
        admission.icd10_discharge_enc = icd10
        admission.discharge_notes_enc = _text(data.get("notes"))
        admission.los_days = length_of_stay(admission.admitted_at, now)
        admission.sdo_status = sdo_status_for(outcome)

        current = await self.admissions.current_assignment(admission.id)
        if current is not None:
            current.to_at = now
            await self._set_bed_status(current.bed_id, "FREE")

        encounter.status = "CLOSED"
        encounter.ended_at = now
        if outcome == "DECEASED":
            patient.status = "DECEASED"
            await self._project_status(
                patient_id=patient.id,
                location="DECEASED",
                condition="CRITICAL",
                source_event="admission.discharged",
                actor=actor,
            )
        elif outcome == "TRANSFER":
            await self._project_status(
                patient_id=patient.id,
                location="TRANSFERRED",
                condition="OBSERVATION",
                source_event="admission.discharged",
                actor=actor,
            )
        else:
            await self._project_status(
                patient_id=patient.id,
                location="NONE",
                condition="STABLE",
                source_event="admission.discharged",
                actor=actor,
            )

        await self.audit.record(
            action="adt.admission_discharged",
            entity="admission",
            entity_id=admission.id,
            patient_id=patient.id,
            actor=actor,
            reason=f"outcome={outcome} los={admission.los_days}",
        )
        await self.session.commit()
        return await self._detail_for(admission, encounter, patient)

    async def cancel_discharge(
        self, *, actor: Actor, admission_id: str, reason: str
    ) -> AdmissionDetail:
        admission, encounter, patient = await self._context_or_404(admission_id)
        if admission.discharged_at is None:
            raise AppError(409, "adt.discharge_not_found")
        if len(reason.strip()) < 10:
            raise AppError(422, "adt.cancel_reason_too_short", {"min_length": 10})
        elapsed = (utcnow() - admission.discharged_at).total_seconds() / 60
        if elapsed > self.settings.adt_discharge_cancel_minutes:
            raise AppError(
                409,
                "adt.discharge_cancel_window_expired",
                {"minutes": self.settings.adt_discharge_cancel_minutes},
            )
        if admission.sdo_status == "COMPLETE":
            raise AppError(409, "adt.discharge_cancel_sdo_complete")

        now = utcnow()
        last = None
        for assignment in await self.admissions.assignments(admission.id):
            if assignment.to_at is not None:
                last = assignment
        reopened_bed = None
        reopened_room = None
        if last is not None:
            bed = await self.beds.get(last.bed_id)
            if bed is None:
                raise AppError(409, "adt.bed_not_available")
            bed_must_be_free(bed.status)
            if await self.beds.open_assignment_for_bed(bed.id) is not None:
                raise AppError(409, "adt.bed_occupied")
            last.to_at = None
            bed.status = "OCCUPIED"
            reopened_bed = bed
            reopened_room = await self.beds.get_room(bed.room_id)

        admission.discharged_at = None
        admission.discharge_outcome = None
        admission.discharge_type_id = None
        admission.discharge_diagnosis_enc = None
        admission.icd10_discharge_enc = None
        admission.discharge_notes_enc = None
        admission.los_days = None
        admission.sdo_status = "DRAFT"
        admission.discharge_cancelled_at = now
        admission.discharge_cancel_reason = reason.strip()
        encounter.status = "OPEN"
        encounter.ended_at = None
        if (
            patient.status == "DECEASED"
            and admission_state(
                admitted_at=admission.admitted_at, discharged_at=admission.discharged_at
            )
            == "ACTIVE"
        ):
            patient.status = "ACTIVE"

        await self._project_status(
            patient_id=patient.id,
            location="ADMITTED",
            condition="OBSERVATION",
            department_id=encounter.department_id,
            room_id=reopened_room.id if reopened_room else None,
            bed_id=reopened_bed.id if reopened_bed else None,
            source_event="admission.discharge_cancelled",
            actor=actor,
        )
        await self.audit.record(
            action="adt.discharge_cancelled",
            entity="admission",
            entity_id=admission.id,
            patient_id=patient.id,
            actor=actor,
            reason=reason.strip()[:300],
        )
        await self.session.commit()
        return await self._detail_for(admission, encounter, patient)

    # -- cartella clinica -------------------------------------------------
    async def add_diagnosis(
        self, *, actor: Actor, admission_id: str, data: Mapping[str, Any]
    ) -> Diagnosis:
        admission, encounter, patient = await self._context_or_404(admission_id)
        self._ensure_encounter_open(encounter)
        coding_system = normalize_coding_system(str(data.get("coding_system") or "ICD10"))
        code = str(data.get("code") or "").strip()
        if not code:
            raise AppError(422, "adt.diagnosis_code_required")
        kind = str(data.get("kind") or "PRIMARY").upper()
        if kind not in enums.DIAGNOSIS_KINDS:
            raise AppError(422, "adt.diagnosis_kind_invalid", {"kind": kind})
        row = Diagnosis(
            encounter_id=encounter.id,
            coding_system=coding_system,
            code=code[:16],
            kind=kind,
            diagnosed_at=utcnow(),
            clinician_id=actor.user_id,
            created_by=actor.user_id or "",
        )
        row.description_enc = _text(data.get("description"))
        await self.clinical.add_diagnosis(row)
        await self.audit.record(
            action="adt.diagnosis_added",
            entity="admission",
            entity_id=admission.id,
            patient_id=patient.id,
            actor=actor,
            reason=f"{coding_system}:{code[:16]}",
        )
        await self.session.commit()
        return row

    async def list_diagnoses(self, admission_id: str) -> list[Diagnosis]:
        _, encounter, _ = await self._context_or_404(admission_id)
        return await self.clinical.diagnoses(encounter.id)

    async def add_intervention(
        self, *, actor: Actor, admission_id: str, data: Mapping[str, Any]
    ) -> Intervention:
        admission, encounter, patient = await self._context_or_404(admission_id)
        self._ensure_active(admission)
        name = str(data.get("name") or "").strip()
        if len(name) < 2:
            raise AppError(422, "adt.intervention_name_required")
        code = str(data.get("code") or "").strip() or "ND"
        outcome = str(data.get("outcome") or "").upper() or None
        if outcome and outcome not in enums.INTERVENTION_OUTCOMES:
            raise AppError(422, "adt.intervention_outcome_invalid", {"outcome": outcome})
        theatre_room_id = str(data.get("theatre_room_id") or "").strip() or None
        if theatre_room_id and await self.beds.get_room(theatre_room_id) is None:
            raise AppError(404, "adt.room_not_found", {"id": theatre_room_id})
        row = Intervention(
            admission_id=admission.id,
            code=code[:16],
            started_at=utcnow(),
            surgeon_id=await self._resolve_surgeon(actor, data.get("surgeon_id")),
            theatre_room_id=theatre_room_id,
            outcome=outcome,
            created_by=actor.user_id or "",
        )
        row.name_enc = name
        row.notes_enc = _text(data.get("notes"))
        await self.clinical.add_intervention(row)
        await self.audit.record(
            action="adt.intervention_added",
            entity="admission",
            entity_id=admission.id,
            patient_id=patient.id,
            actor=actor,
            reason=code[:16],
        )
        await self.session.commit()
        return row

    async def list_interventions(self, admission_id: str) -> list[Intervention]:
        admission, _, _ = await self._context_or_404(admission_id)
        return await self.clinical.interventions(admission.id)

    async def add_note(
        self, *, actor: Actor, admission_id: str, data: Mapping[str, Any]
    ) -> ClinicalNote:
        admission, encounter, patient = await self._context_or_404(admission_id)
        self._ensure_encounter_open(encounter)
        note_type = str(data.get("note_type") or "PROGRESS").upper()
        if note_type not in enums.NOTE_TYPES:
            raise AppError(422, "adt.note_type_invalid", {"note_type": note_type})
        body = str(data.get("body") or "").strip()
        if len(body) < 3:
            raise AppError(422, "adt.note_body_required", {"min_length": 3})
        corrects_note_id = str(data.get("corrects_note_id") or "").strip() or None
        if corrects_note_id:
            original = await self.clinical.get_note(corrects_note_id)
            if original is None or original.encounter_id != encounter.id:
                raise AppError(404, "adt.note_not_found", {"id": corrects_note_id})
        row = ClinicalNote(
            encounter_id=encounter.id,
            note_type=note_type,
            corrects_note_id=corrects_note_id,
            recorded_at=utcnow(),
            author_id=actor.user_id or "",
            author_role=actor.role,
        )
        row.body_enc = body
        await self.clinical.add_note(row)
        await self.audit.record(
            action="adt.note_added",
            entity="admission",
            entity_id=admission.id,
            patient_id=patient.id,
            actor=actor,
            reason=f"type={note_type}"
            + (f" corrects={corrects_note_id}" if corrects_note_id else ""),
        )
        await self.session.commit()
        return row

    async def list_notes(
        self, *, actor: Actor, admission_id: str, limit: int = 100
    ) -> list[ClinicalNote]:
        admission, encounter, patient = await self._context_or_404(admission_id)
        rows = await self.clinical.notes(encounter.id, limit=min(limit, 200))
        await self.audit.record(
            action="adt.notes_viewed",
            entity="admission",
            entity_id=admission.id,
            patient_id=patient.id,
            actor=actor,
        )
        await self.session.commit()
        return rows

    async def add_observation(
        self, *, actor: Actor, admission_id: str, data: Mapping[str, Any]
    ) -> Observation:
        admission, encounter, patient = await self._context_or_404(admission_id)
        self._ensure_encounter_open(encounter)
        kind = str(data.get("kind") or "VITAL_SIGNS").upper()
        if kind not in enums.OBSERVATION_KINDS:
            raise AppError(422, "adt.observation_kind_invalid", {"kind": kind})
        context = str(data.get("context") or "WARD").upper()
        if context not in enums.OBSERVATION_CONTEXTS:
            raise AppError(422, "adt.observation_context_invalid", {"context": context})
        values = validate_vitals(data.get("values") or {})
        if not values:
            raise AppError(422, "adt.observation_values_required")

        news2 = compute_news2(values)
        row = Observation(
            encounter_id=encounter.id,
            context=context,
            kind=kind,
            measured_at=utcnow(),
            recorded_by=actor.user_id or "",
            news2_score=news2.score,
            is_abnormal=news2.is_abnormal,
            gcs_total=int(values["gcs_total"]) if "gcs_total" in values else None,
            pain_nrs=int(values["pain_nrs"]) if "pain_nrs" in values else None,
        )
        row.values_json_enc = json.dumps(values, sort_keys=True)
        await self.clinical.add_observation(row)
        await self.audit.record(
            action="adt.observation_added",
            entity="admission",
            entity_id=admission.id,
            patient_id=patient.id,
            actor=actor,
            reason=f"news2={news2.score} abnormal={news2.is_abnormal}",
        )
        await self.session.commit()
        return row

    async def list_observations(self, admission_id: str, *, limit: int = 100) -> list[Observation]:
        _, encounter, _ = await self._context_or_404(admission_id)
        return await self.clinical.observations(encounter.id, limit=min(limit, 200))

    async def add_handover(
        self, *, actor: Actor, admission_id: str, data: Mapping[str, Any]
    ) -> NursingHandover:
        admission, encounter, patient = await self._context_or_404(admission_id)
        self._ensure_encounter_open(encounter)
        shift = str(data.get("shift") or "").upper()
        if shift not in enums.SHIFTS:
            raise AppError(422, "adt.shift_invalid", {"shift": shift})
        body = str(data.get("body") or "").strip()
        if len(body) < 3:
            raise AppError(422, "adt.handover_body_required", {"min_length": 3})
        row = NursingHandover(
            encounter_id=encounter.id,
            shift=shift,
            recorded_at=utcnow(),
            author_id=actor.user_id or "",
            received_by=str(data.get("received_by") or "").strip() or None,
        )
        row.body_enc = body
        row.needs_enc = _text(data.get("needs"))
        await self.clinical.add_handover(row)
        await self.audit.record(
            action="adt.handover_added",
            entity="admission",
            entity_id=admission.id,
            patient_id=patient.id,
            actor=actor,
            reason=f"shift={shift}",
        )
        await self.session.commit()
        return row

    async def list_handovers(self, admission_id: str, *, limit: int = 100) -> list[NursingHandover]:
        _, encounter, _ = await self._context_or_404(admission_id)
        return await self.clinical.handovers(encounter.id, limit=min(limit, 200))

    # -- interni ----------------------------------------------------------
    async def _resolve_surgeon(self, actor: Actor, value: Any) -> str | None:
        """Risolve l'id utente del chirurgo; accetta anche lo username."""
        raw = str(value or "").strip()
        if not raw:
            return actor.user_id
        user = await self.users.get(raw)
        if user is None and actor.user_id:
            current = await self.users.get(actor.user_id)
            if current is not None:
                user = await self.users.get_by_username(current.organization_id, raw)
        if user is None or not user.active:
            raise AppError(422, "adt.surgeon_not_found", {"value": raw})
        return user.id

    async def _patient_or_404(self, patient_id: str) -> Patient:
        patient = await self.patients.get(patient_id)
        if patient is None:
            raise AppError(404, "patient.not_found", {"patient_id": patient_id})
        return patient

    async def _bed_or_404(self, bed_id: str) -> Bed:
        bed = await self.beds.get(bed_id)
        if bed is None:
            raise AppError(404, "adt.bed_not_found", {"id": bed_id})
        return bed

    async def _context_or_404(self, admission_id: str) -> tuple[Admission, Encounter, Patient]:
        admission = await self.admissions.get(admission_id)
        if admission is None:
            raise AppError(404, "adt.admission_not_found", {"id": admission_id})
        encounter = await self.encounters.get(admission.encounter_id)
        if encounter is None:
            raise AppError(500, "adt.encounter_missing")
        patient = await self.patients.get(encounter.patient_id)
        if patient is None:
            raise AppError(500, "adt.patient_missing")
        return admission, encounter, patient

    async def _detail_for(
        self, admission: Admission, encounter: Encounter, patient: Patient
    ) -> AdmissionDetail:
        bed: Bed | None = None
        room: Room | None = None
        current = await self.admissions.current_assignment(admission.id)
        if current is not None:
            bed = await self.beds.get(current.bed_id)
            if bed is not None:
                room = await self.beds.get_room(bed.room_id)
        department = (
            await self.beds.get_department(encounter.department_id)
            if encounter.department_id
            else None
        )
        return self._detail(
            admission,
            encounter,
            patient,
            bed,
            room,
            department,
            await self.admissions.transfers(admission.id),
            await self.clinical.diagnoses(encounter.id),
            await self.clinical.interventions(admission.id),
        )

    @staticmethod
    def _detail(
        admission: Admission,
        encounter: Encounter,
        patient: Patient,
        bed: Bed | None,
        room: Room | None,
        department: Department | None,
        transfers: list[Transfer],
        diagnoses: list[Diagnosis],
        interventions: list[Intervention],
    ) -> AdmissionDetail:
        return AdmissionDetail(
            admission=admission,
            encounter=encounter,
            patient=patient,
            bed=bed,
            room=room,
            department=department,
            transfers=transfers,
            diagnoses=diagnoses,
            interventions=interventions,
        )

    async def _assignable_bed(self, *, bed_id: str, department_id: str) -> tuple[Bed, Room]:
        bed = await self._bed_or_404(bed_id)
        room = await self.beds.get_room(bed.room_id)
        if room is None:
            raise AppError(500, "adt.room_missing", {"bed_id": bed_id})
        if room.department_id != department_id:
            raise AppError(409, "adt.bed_department_mismatch")
        bed_must_be_free(bed.status)
        if await self.beds.open_assignment_for_bed(bed.id) is not None:
            raise AppError(409, "adt.bed_occupied")
        return bed, room

    async def _set_bed_status(self, bed_id: str, status: str) -> None:
        bed = await self.beds.get(bed_id)
        if bed is not None:
            bed.status = status

    def _ensure_active(self, admission: Admission) -> None:
        if admission.discharged_at is not None:
            raise AppError(409, "adt.admission_closed")

    @staticmethod
    def _ensure_encounter_open(encounter: Encounter) -> None:
        if encounter.status != "OPEN":
            raise AppError(409, "adt.encounter_closed", {"status": encounter.status})

    async def _project_status(
        self,
        *,
        patient_id: str,
        location: str,
        condition: str,
        source_event: str,
        actor: Actor,
        encounter_id: str | None = None,
        department_id: str | None = None,
        room_id: str | None = None,
        bed_id: str | None = None,
    ) -> None:
        """Aggiorna ``patient_status`` e il suo storico dopo un evento ADT."""
        now = utcnow()
        open_row = await self.patients.open_history_row(patient_id)
        if open_row is not None:
            await self.patients.close_history(open_row.id, now)
        status = await self.patients.get_status(patient_id)
        if status is None:
            status = PatientStatus(patient_id=patient_id)
            await self.patients.add_status(status)
        status.location_type = location
        status.clinical_condition = condition
        status.department_id = department_id
        status.room_id = room_id
        status.bed_id = bed_id
        status.encounter_id = encounter_id
        status.updated_by = actor.user_id
        await self.patients.add_history(
            PatientStatusHistory(
                patient_id=patient_id,
                location_type=location,
                department_id=department_id,
                bed_id=bed_id,
                clinical_condition=condition,
                source_event=source_event,
                from_at=now,
                actor_id=actor.user_id,
            )
        )


def _text(value: Any) -> str | None:
    text = str(value).strip() if value not in (None, "") else ""
    return text or None
