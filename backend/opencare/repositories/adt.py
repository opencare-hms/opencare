# SPDX-License-Identifier: AGPL-3.0-or-later
"""Repository ADT (nessun commit, ADR-03)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from opencare.db.models import (
    Admission,
    Bed,
    BedAssignment,
    ClinicalNote,
    Department,
    Diagnosis,
    DischargeType,
    Encounter,
    Intervention,
    NursingHandover,
    Observation,
    Patient,
    Room,
    Transfer,
)


class BedRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get(self, bed_id: str) -> Bed | None:
        return await self.session.get(Bed, bed_id)

    async def get_room(self, room_id: str) -> Room | None:
        return await self.session.get(Room, room_id)

    async def get_department(self, department_id: str) -> Department | None:
        return await self.session.get(Department, department_id)

    async def open_assignment_for_bed(self, bed_id: str) -> BedAssignment | None:
        return await self.session.scalar(
            select(BedAssignment).where(
                BedAssignment.bed_id == bed_id, BedAssignment.to_at.is_(None)
            )
        )

    async def last_assignment_for_bed(self, bed_id: str) -> BedAssignment | None:
        return await self.session.scalar(
            select(BedAssignment)
            .where(BedAssignment.bed_id == bed_id)
            .order_by(BedAssignment.from_at.desc())
        )

    async def board_rows(self) -> list[dict]:
        result = await self.session.execute(
            text(
                """
                SELECT d.id AS department_id, d.code AS department_code,
                       d.name AS department_name, d.kind AS department_kind,
                       r.id AS room_id, r.code AS room_code, r.name AS room_name,
                       b.id AS bed_id, b.code AS bed_code, b.status AS bed_status,
                       b.isolation_capable, b.block_reason,
                       a.id AS admission_id, e.id AS encounter_id, e.patient_id,
                       p.chart_number, p.last_name, p.first_name, p.sex,
                       a.admitted_at, a.responsible_doctor_id
                FROM departments d
                LEFT JOIN rooms r ON r.department_id = d.id AND r.active = 1
                LEFT JOIN beds b ON b.room_id = r.id
                LEFT JOIN bed_assignments ba ON ba.bed_id = b.id AND ba.to_at IS NULL
                LEFT JOIN admissions a ON a.id = ba.admission_id
                LEFT JOIN encounters e ON e.id = a.encounter_id
                LEFT JOIN patients p ON p.id = e.patient_id
                WHERE d.active = 1
                ORDER BY d.name, r.code, b.code
                """
            )
        )
        return [dict(row) for row in result.mappings()]

    async def bed_history(self, bed_id: str) -> list[dict]:
        result = await self.session.execute(
            text(
                """
                SELECT ba.id, ba.admission_id, ba.from_at, ba.to_at,
                       a.discharged_at, e.patient_id, p.chart_number,
                       p.last_name, p.first_name
                FROM bed_assignments ba
                JOIN admissions a ON a.id = ba.admission_id
                JOIN encounters e ON e.id = a.encounter_id
                JOIN patients p ON p.id = e.patient_id
                WHERE ba.bed_id = :bed_id
                ORDER BY ba.from_at DESC
                """
            ),
            {"bed_id": bed_id},
        )
        return [dict(row) for row in result.mappings()]


class AdmissionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get(self, admission_id: str) -> Admission | None:
        return await self.session.get(Admission, admission_id)

    async def add(self, admission: Admission) -> Admission:
        self.session.add(admission)
        await self.session.flush()
        return admission

    async def active_for_patient(self, patient_id: str) -> Admission | None:
        return await self.session.scalar(
            select(Admission)
            .join(Encounter, Encounter.id == Admission.encounter_id)
            .where(
                Encounter.patient_id == patient_id,
                Admission.discharged_at.is_(None),
            )
            .order_by(Admission.admitted_at.desc())
        )

    async def list(
        self,
        *,
        department_id: str | None = None,
        active_only: bool = False,
        patient_id: str | None = None,
        cursor: str | None = None,
        limit: int = 25,
    ) -> list[tuple[Admission, Encounter, Patient]]:
        stmt = (
            select(Admission, Encounter, Patient)
            .join(Encounter, Encounter.id == Admission.encounter_id)
            .join(Patient, Patient.id == Encounter.patient_id)
            .order_by(Admission.id.desc())
            .limit(limit)
        )
        if department_id:
            stmt = stmt.where(Encounter.department_id == department_id)
        if active_only:
            stmt = stmt.where(Admission.discharged_at.is_(None))
        if patient_id:
            stmt = stmt.where(Encounter.patient_id == patient_id)
        if cursor:
            stmt = stmt.where(Admission.id < cursor)
        rows = await self.session.execute(stmt)
        return [(admission, encounter, patient) for admission, encounter, patient in rows.all()]

    async def current_assignment(self, admission_id: str) -> BedAssignment | None:
        return await self.session.scalar(
            select(BedAssignment)
            .where(
                BedAssignment.admission_id == admission_id,
                BedAssignment.to_at.is_(None),
            )
            .order_by(BedAssignment.from_at.desc())
        )

    async def assignments(self, admission_id: str) -> list[BedAssignment]:
        return list(
            (
                await self.session.scalars(
                    select(BedAssignment)
                    .where(BedAssignment.admission_id == admission_id)
                    .order_by(BedAssignment.from_at)
                )
            ).all()
        )

    async def add_assignment(self, assignment: BedAssignment) -> BedAssignment:
        self.session.add(assignment)
        await self.session.flush()
        return assignment

    async def close_assignment(self, assignment: BedAssignment, at: datetime) -> None:
        assignment.to_at = at
        await self.session.flush()

    async def add_transfer(self, transfer: Transfer) -> Transfer:
        self.session.add(transfer)
        await self.session.flush()
        return transfer

    async def transfers(self, admission_id: str) -> list[Transfer]:
        return list(
            (
                await self.session.scalars(
                    select(Transfer)
                    .where(Transfer.admission_id == admission_id)
                    .order_by(Transfer.occurred_at)
                )
            ).all()
        )


class EncounterRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get(self, encounter_id: str) -> Encounter | None:
        return await self.session.get(Encounter, encounter_id)

    async def add(self, encounter: Encounter) -> Encounter:
        self.session.add(encounter)
        await self.session.flush()
        return encounter


class DischargeTypeRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get(self, discharge_type_id: str) -> DischargeType | None:
        return await self.session.get(DischargeType, discharge_type_id)

    async def list_active(self) -> list[DischargeType]:
        return list(
            (
                await self.session.scalars(
                    select(DischargeType)
                    .where(DischargeType.active.is_(True))
                    .order_by(DischargeType.code)
                )
            ).all()
        )

    async def get_by_code(self, code: str) -> DischargeType | None:
        return await self.session.scalar(select(DischargeType).where(DischargeType.code == code))

    async def add(self, row: DischargeType) -> DischargeType:
        self.session.add(row)
        await self.session.flush()
        return row


class ClinicalRepository:
    """Diagnosi, interventi, diario, parametri e consegne."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add_diagnosis(self, row: Diagnosis) -> Diagnosis:
        self.session.add(row)
        await self.session.flush()
        return row

    async def diagnoses(self, encounter_id: str) -> list[Diagnosis]:
        return list(
            (
                await self.session.scalars(
                    select(Diagnosis)
                    .where(Diagnosis.encounter_id == encounter_id)
                    .order_by(Diagnosis.diagnosed_at)
                )
            ).all()
        )

    async def add_intervention(self, row: Intervention) -> Intervention:
        self.session.add(row)
        await self.session.flush()
        return row

    async def interventions(self, admission_id: str) -> list[Intervention]:
        return list(
            (
                await self.session.scalars(
                    select(Intervention)
                    .where(Intervention.admission_id == admission_id)
                    .order_by(Intervention.started_at)
                )
            ).all()
        )

    async def add_note(self, row: ClinicalNote) -> ClinicalNote:
        self.session.add(row)
        await self.session.flush()
        return row

    async def get_note(self, note_id: str) -> ClinicalNote | None:
        return await self.session.get(ClinicalNote, note_id)

    async def notes(self, encounter_id: str, *, limit: int = 100) -> list[ClinicalNote]:
        return list(
            (
                await self.session.scalars(
                    select(ClinicalNote)
                    .where(ClinicalNote.encounter_id == encounter_id)
                    .order_by(ClinicalNote.recorded_at.desc())
                    .limit(limit)
                )
            ).all()
        )

    async def add_observation(self, row: Observation) -> Observation:
        self.session.add(row)
        await self.session.flush()
        return row

    async def observations(self, encounter_id: str, *, limit: int = 100) -> list[Observation]:
        return list(
            (
                await self.session.scalars(
                    select(Observation)
                    .where(Observation.encounter_id == encounter_id)
                    .order_by(Observation.measured_at.desc())
                    .limit(limit)
                )
            ).all()
        )

    async def add_handover(self, row: NursingHandover) -> NursingHandover:
        self.session.add(row)
        await self.session.flush()
        return row

    async def handovers(self, encounter_id: str, *, limit: int = 100) -> list[NursingHandover]:
        return list(
            (
                await self.session.scalars(
                    select(NursingHandover)
                    .where(NursingHandover.encounter_id == encounter_id)
                    .order_by(NursingHandover.recorded_at.desc())
                    .limit(limit)
                )
            ).all()
        )
