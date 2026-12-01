# SPDX-License-Identifier: AGPL-3.0-or-later
"""Repository del Pronto Soccorso (nessun commit, ADR-03)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from opencare.db.models import (
    Admission,
    Department,
    Encounter,
    ErAccess,
    ErAssignment,
    ErClosure,
    ErConsultation,
    ErFamilyCommunication,
    ErMedicationAdmin,
    ErNote,
    ErProcedure,
    ErStateTransition,
    ErTriage,
    FastTrack,
    Patient,
    Room,
    TriageCode,
    TriageRule,
)

_DATETIME_COLUMNS = ("registered_at", "triaged_at", "visit_started_at", "closed_at")


def _normalize_row(row: dict) -> dict:
    """SQLite restituisce le date come testo: riporta i datetime a oggetti."""
    for key in _DATETIME_COLUMNS:
        value = row.get(key)
        if isinstance(value, str) and value:
            row[key] = datetime.fromisoformat(value)
    return row


class ErRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # -- accessi ----------------------------------------------------------
    async def get_access(self, access_id: str) -> ErAccess | None:
        return await self.session.get(ErAccess, access_id)

    async def get_by_idempotency(self, key: str) -> ErAccess | None:
        return await self.session.scalar(
            select(ErAccess).where(ErAccess.idempotency_key == key)
        )

    async def add_access(self, access: ErAccess) -> ErAccess:
        self.session.add(access)
        await self.session.flush()
        return access

    async def access_rows(
        self,
        *,
        open_only: bool = False,
        state: str | None = None,
        color: str | None = None,
        room_id: str | None = None,
        from_ts: datetime | None = None,
        to_ts: datetime | None = None,
        cursor: str | None = None,
        limit: int = 50,
    ) -> list[dict]:
        clauses = ["1 = 1"]
        params: dict[str, object] = {"limit": limit}
        if open_only:
            clauses.append("a.closed_at IS NULL")
        if state:
            clauses.append("a.state = :state")
            params["state"] = state
        if color:
            clauses.append("a.current_triage_code = :color")
            params["color"] = color
        if room_id:
            clauses.append("a.current_room_id = :room_id")
            params["room_id"] = room_id
        if from_ts:
            clauses.append("a.registered_at >= :from_ts")
            params["from_ts"] = from_ts
        if to_ts:
            clauses.append("a.registered_at < :to_ts")
            params["to_ts"] = to_ts
        if cursor:
            clauses.append("a.id < :cursor")
            params["cursor"] = cursor
        result = await self.session.execute(
            text(
                f"""
                SELECT a.id, a.access_number, a.patient_id, a.encounter_id, a.state,
                       a.arrival_mode, a.current_triage_code, a.current_room_id,
                       a.current_clinician_id, a.registered_at, a.triaged_at,
                       a.visit_started_at, a.closed_at, a.wait_target_minutes,
                       a.proposed_department_id, a.is_anonymous, a.source,
                       p.chart_number, p.last_name, p.first_name, p.sex, p.birth_date,
                       c.target_minutes AS triage_target, c.color_hex, c.priority,
                       r.code AS room_code, r.kind AS room_kind,
                       cl.outcome AS closure_outcome, cl.ticket_due
                FROM er_accesses a
                JOIN patients p ON p.id = a.patient_id
                LEFT JOIN triage_codes c ON c.code = a.current_triage_code
                LEFT JOIN rooms r ON r.id = a.current_room_id
                LEFT JOIN er_closures cl ON cl.er_access_id = a.id
                WHERE {' AND '.join(clauses)}
                ORDER BY a.id DESC
                LIMIT :limit
                """
            ),
            params,
        )
        return [_normalize_row(dict(row)) for row in result.mappings()]

    async def open_board_rows(self) -> list[dict]:
        result = await self.session.execute(
            text(
                """
                SELECT a.id, a.access_number, a.patient_id, a.state,
                       a.current_triage_code, a.current_room_id,
                       a.current_clinician_id, a.registered_at, a.triaged_at,
                       a.visit_started_at, a.wait_target_minutes,
                       a.proposed_department_id,
                       p.chart_number, p.last_name, p.first_name, p.sex, p.birth_date,
                       c.target_minutes AS triage_target, c.color_hex, c.priority,
                       r.code AS room_code, r.kind AS room_kind,
                       u.full_name AS clinician_name
                FROM er_accesses a
                JOIN patients p ON p.id = a.patient_id
                LEFT JOIN triage_codes c ON c.code = a.current_triage_code
                LEFT JOIN rooms r ON r.id = a.current_room_id
                LEFT JOIN users u ON u.id = a.current_clinician_id
                WHERE a.closed_at IS NULL
                ORDER BY COALESCE(c.priority, 9), a.registered_at
                """
            )
        )
        return [_normalize_row(dict(row)) for row in result.mappings()]

    async def er_rooms(self) -> list[dict]:
        result = await self.session.execute(
            text(
                """
                SELECT r.id, r.code, r.name, r.kind, r.capacity, d.id AS department_id,
                       d.code AS department_code, d.name AS department_name
                FROM rooms r
                JOIN departments d ON d.id = r.department_id
                WHERE d.is_er = 1 AND d.active = 1 AND r.active = 1
                ORDER BY r.code
                """
            )
        )
        return [dict(row) for row in result.mappings()]

    async def er_department(self) -> Department | None:
        return await self.session.scalar(
            select(Department).where(Department.is_er.is_(True), Department.active.is_(True))
        )

    async def get_patient(self, patient_id: str) -> Patient | None:
        return await self.session.get(Patient, patient_id)

    async def get_encounter(self, encounter_id: str) -> Encounter | None:
        return await self.session.get(Encounter, encounter_id)

    async def get_admission(self, admission_id: str) -> Admission | None:
        return await self.session.get(Admission, admission_id)

    async def get_department(self, department_id: str) -> Department | None:
        return await self.session.get(Department, department_id)

    async def get_room(self, room_id: str) -> Room | None:
        return await self.session.get(Room, room_id)

    # -- transizioni ------------------------------------------------------
    async def add_transition(self, row: ErStateTransition) -> ErStateTransition:
        self.session.add(row)
        await self.session.flush()
        return row

    async def transitions(self, access_id: str) -> list[ErStateTransition]:
        return list(
            (
                await self.session.scalars(
                    select(ErStateTransition)
                    .where(ErStateTransition.er_access_id == access_id)
                    .order_by(ErStateTransition.occurred_at, ErStateTransition.id)
                )
            ).all()
        )

    async def last_transition(self, access_id: str) -> ErStateTransition | None:
        return await self.session.scalar(
            select(ErStateTransition)
            .where(ErStateTransition.er_access_id == access_id)
            .order_by(ErStateTransition.occurred_at.desc(), ErStateTransition.id.desc())
        )

    # -- triage -----------------------------------------------------------
    async def triage_codes(self) -> list[TriageCode]:
        return list(
            (
                await self.session.scalars(
                    select(TriageCode)
                    .where(TriageCode.active.is_(True))
                    .order_by(TriageCode.priority)
                )
            ).all()
        )

    async def triage_code(self, code: str) -> TriageCode | None:
        return await self.session.scalar(
            select(TriageCode).where(TriageCode.code == code)
        )

    async def rules(self) -> list[TriageRule]:
        return list(
            (
                await self.session.scalars(
                    select(TriageRule)
                    .where(TriageRule.active.is_(True))
                    .order_by(TriageRule.priority)
                )
            ).all()
        )

    async def fast_tracks(self) -> list[FastTrack]:
        return list(
            (
                await self.session.scalars(
                    select(FastTrack).where(FastTrack.active.is_(True))
                )
            ).all()
        )

    async def add_triage(self, row: ErTriage) -> ErTriage:
        self.session.add(row)
        await self.session.flush()
        return row

    async def triages(self, access_id: str) -> list[ErTriage]:
        return list(
            (
                await self.session.scalars(
                    select(ErTriage)
                    .where(ErTriage.er_access_id == access_id)
                    .order_by(ErTriage.sequence)
                )
            ).all()
        )

    async def next_triage_sequence(self, access_id: str) -> int:
        value = await self.session.scalar(
            select(func.max(ErTriage.sequence)).where(
                ErTriage.er_access_id == access_id
            )
        )
        return int(value or 0) + 1

    async def count_triages(self, access_id: str) -> int:
        value = await self.session.scalar(
            select(func.count(ErTriage.id)).where(ErTriage.er_access_id == access_id)
        )
        return int(value or 0)

    # -- assegnazioni -----------------------------------------------------
    async def open_assignment(self, access_id: str) -> ErAssignment | None:
        return await self.session.scalar(
            select(ErAssignment).where(
                ErAssignment.er_access_id == access_id, ErAssignment.to_at.is_(None)
            )
        )

    async def add_assignment(self, row: ErAssignment) -> ErAssignment:
        self.session.add(row)
        await self.session.flush()
        return row

    # -- cartella ---------------------------------------------------------
    async def add_note(self, row: ErNote) -> ErNote:
        self.session.add(row)
        await self.session.flush()
        return row

    async def get_note(self, note_id: str) -> ErNote | None:
        return await self.session.get(ErNote, note_id)

    async def notes(self, access_id: str, *, limit: int = 200) -> list[ErNote]:
        return list(
            (
                await self.session.scalars(
                    select(ErNote)
                    .where(ErNote.er_access_id == access_id)
                    .order_by(ErNote.recorded_at.desc())
                    .limit(limit)
                )
            ).all()
        )

    async def add_consultation(self, row: ErConsultation) -> ErConsultation:
        self.session.add(row)
        await self.session.flush()
        return row

    async def get_consultation(self, consultation_id: str) -> ErConsultation | None:
        return await self.session.get(ErConsultation, consultation_id)

    async def consultations(self, access_id: str) -> list[ErConsultation]:
        return list(
            (
                await self.session.scalars(
                    select(ErConsultation)
                    .where(ErConsultation.er_access_id == access_id)
                    .order_by(ErConsultation.requested_at)
                )
            ).all()
        )

    async def add_procedure(self, row: ErProcedure) -> ErProcedure:
        self.session.add(row)
        await self.session.flush()
        return row

    async def procedures(self, access_id: str) -> list[ErProcedure]:
        return list(
            (
                await self.session.scalars(
                    select(ErProcedure)
                    .where(ErProcedure.er_access_id == access_id)
                    .order_by(ErProcedure.performed_at.desc())
                )
            ).all()
        )

    async def add_medication(self, row: ErMedicationAdmin) -> ErMedicationAdmin:
        self.session.add(row)
        await self.session.flush()
        return row

    async def medications(self, access_id: str) -> list[ErMedicationAdmin]:
        return list(
            (
                await self.session.scalars(
                    select(ErMedicationAdmin)
                    .where(ErMedicationAdmin.er_access_id == access_id)
                    .order_by(ErMedicationAdmin.administered_at.desc())
                )
            ).all()
        )

    async def add_family_communication(
        self, row: ErFamilyCommunication
    ) -> ErFamilyCommunication:
        self.session.add(row)
        await self.session.flush()
        return row

    async def family_communications(self, access_id: str) -> list[ErFamilyCommunication]:
        return list(
            (
                await self.session.scalars(
                    select(ErFamilyCommunication)
                    .where(ErFamilyCommunication.er_access_id == access_id)
                    .order_by(ErFamilyCommunication.occurred_at.desc())
                )
            ).all()
        )

    # -- chiusura ---------------------------------------------------------
    async def get_closure(self, access_id: str) -> ErClosure | None:
        return await self.session.scalar(
            select(ErClosure).where(ErClosure.er_access_id == access_id)
        )

    async def add_closure(self, row: ErClosure) -> ErClosure:
        self.session.add(row)
        await self.session.flush()
        return row
