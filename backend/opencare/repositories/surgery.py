# SPDX-License-Identifier: AGPL-3.0-or-later
"""Query del blocco operatorio."""

from __future__ import annotations

from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from opencare.db.models import (
    Admission,
    Department,
    OperatingSession,
    Patient,
    Room,
    SurgicalProcedure,
)


class SurgeryRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_session(self, session_id: str) -> OperatingSession | None:
        return await self.session.get(OperatingSession, session_id)

    async def add_session(self, operating: OperatingSession) -> None:
        self.session.add(operating)

    async def sessions(
        self, *, on_date: date | None, status: str | None, limit: int
    ) -> list[tuple[OperatingSession, str | None]]:
        statement = (
            select(OperatingSession, Room.name)
            .outerjoin(Room, Room.id == OperatingSession.room_id)
            .order_by(OperatingSession.session_date.desc(), OperatingSession.start_at)
            .limit(limit)
        )
        if on_date is not None:
            statement = statement.where(OperatingSession.session_date == on_date)
        if status:
            statement = statement.where(OperatingSession.status == status)
        return [(row[0], row[1]) for row in (await self.session.execute(statement)).all()]

    async def procedure(self, procedure_id: str) -> SurgicalProcedure | None:
        return await self.session.get(SurgicalProcedure, procedure_id)

    async def add_procedure(self, procedure: SurgicalProcedure) -> None:
        self.session.add(procedure)

    async def procedures(self, session_id: str) -> list[SurgicalProcedure]:
        return list(
            (
                await self.session.scalars(
                    select(SurgicalProcedure)
                    .where(SurgicalProcedure.session_id == session_id)
                    .order_by(SurgicalProcedure.scheduled_at, SurgicalProcedure.created_at)
                )
            ).all()
        )

    async def patient(self, patient_id: str) -> Patient | None:
        return await self.session.get(Patient, patient_id)

    async def admission(self, admission_id: str) -> Admission | None:
        return await self.session.get(Admission, admission_id)

    async def room(self, room_id: str) -> Room | None:
        return await self.session.get(Room, room_id)

    async def department(self, department_id: str) -> Department | None:
        return await self.session.get(Department, department_id)
