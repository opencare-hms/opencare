# SPDX-License-Identifier: AGPL-3.0-or-later
"""Query delle prestazioni sanitarie."""

from __future__ import annotations

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from opencare.db.models import (
    Admission,
    AdmissionProcedure,
    Encounter,
    HealthcareProcedure,
)


class ProcedureRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def admission_context(
        self, admission_id: str
    ) -> tuple[Admission, Encounter] | None:
        statement = (
            select(Admission, Encounter)
            .join(Encounter, Encounter.id == Admission.encounter_id)
            .where(Admission.id == admission_id)
        )
        row = (await self.session.execute(statement)).first()
        if row is None:
            return None
        return row[0], row[1]

    async def catalog(
        self,
        *,
        query: str | None,
        category: str | None,
        limit: int,
        offset: int,
    ) -> tuple[list[HealthcareProcedure], int]:
        statement = select(HealthcareProcedure).where(HealthcareProcedure.active.is_(True))
        count_statement = select(func.count(HealthcareProcedure.id)).where(
            HealthcareProcedure.active.is_(True)
        )
        if category:
            statement = statement.where(HealthcareProcedure.category == category)
            count_statement = count_statement.where(
                HealthcareProcedure.category == category
            )
        if query:
            pattern = f"%{query.lower()}%"
            condition = or_(
                func.lower(HealthcareProcedure.name).like(pattern),
                func.lower(HealthcareProcedure.code).like(pattern),
            )
            statement = statement.where(condition)
            count_statement = count_statement.where(condition)
        statement = (
            statement.order_by(HealthcareProcedure.category, HealthcareProcedure.name)
            .limit(limit)
            .offset(offset)
        )
        rows = list((await self.session.scalars(statement)).all())
        total = int((await self.session.scalar(count_statement)) or 0)
        return rows, total

    async def procedure(self, procedure_id: str) -> HealthcareProcedure | None:
        return await self.session.get(HealthcareProcedure, procedure_id)

    async def row(self, record_id: str) -> AdmissionProcedure | None:
        return await self.session.get(AdmissionProcedure, record_id)

    async def rows_for_admission(
        self, admission_id: str
    ) -> list[tuple[AdmissionProcedure, HealthcareProcedure]]:
        statement = (
            select(AdmissionProcedure, HealthcareProcedure)
            .join(
                HealthcareProcedure,
                HealthcareProcedure.id == AdmissionProcedure.procedure_id,
            )
            .where(AdmissionProcedure.admission_id == admission_id)
            .order_by(AdmissionProcedure.performed_on.desc(), AdmissionProcedure.created_at)
        )
        return [(row[0], row[1]) for row in (await self.session.execute(statement)).all()]

    async def add(self, row: AdmissionProcedure) -> None:
        self.session.add(row)

    async def delete(self, row: AdmissionProcedure) -> None:
        await self.session.delete(row)
