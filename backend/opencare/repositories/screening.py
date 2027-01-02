# SPDX-License-Identifier: AGPL-3.0-or-later
"""Query degli screening oncologici."""

from __future__ import annotations

from datetime import date

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from opencare.db.models import (
    Patient,
    ScreeningExclusion,
    ScreeningInvitation,
    ScreeningProgram,
)


class ScreeningRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def patient(self, patient_id: str) -> Patient | None:
        return await self.session.get(Patient, patient_id)

    async def program(self, program_id: str) -> ScreeningProgram | None:
        return await self.session.get(ScreeningProgram, program_id)

    async def program_by_code(self, code: str) -> ScreeningProgram | None:
        return await self.session.scalar(
            select(ScreeningProgram).where(ScreeningProgram.code == code)
        )

    async def programs(self, *, active_only: bool) -> list[ScreeningProgram]:
        statement = select(ScreeningProgram).order_by(ScreeningProgram.name)
        if active_only:
            statement = statement.where(ScreeningProgram.active.is_(True))
        return list((await self.session.scalars(statement)).all())

    async def add_program(self, program: ScreeningProgram) -> None:
        self.session.add(program)

    async def invitation(self, invitation_id: str) -> ScreeningInvitation | None:
        return await self.session.get(ScreeningInvitation, invitation_id)

    async def add_invitation(self, invitation: ScreeningInvitation) -> None:
        self.session.add(invitation)

    async def invitations(
        self,
        *,
        program_id: str | None,
        status: str | None,
        patient_id: str | None,
        limit: int,
    ) -> list[tuple[ScreeningInvitation, Patient]]:
        statement = (
            select(ScreeningInvitation, Patient)
            .join(Patient, Patient.id == ScreeningInvitation.patient_id)
            .order_by(
                ScreeningInvitation.scheduled_on.desc(),
                ScreeningInvitation.created_at.desc(),
            )
            .limit(limit)
        )
        if program_id:
            statement = statement.where(ScreeningInvitation.program_id == program_id)
        if status:
            statement = statement.where(ScreeningInvitation.status == status)
        if patient_id:
            statement = statement.where(ScreeningInvitation.patient_id == patient_id)
        return [(row[0], row[1]) for row in (await self.session.execute(statement)).all()]

    async def open_invitation(
        self, program_id: str, patient_id: str
    ) -> ScreeningInvitation | None:
        return await self.session.scalar(
            select(ScreeningInvitation)
            .where(
                ScreeningInvitation.program_id == program_id,
                ScreeningInvitation.patient_id == patient_id,
                ScreeningInvitation.status.in_(
                    ("PLANNED", "SENT", "BOOKED", "PERFORMED")
                ),
                ScreeningInvitation.closed_at.is_(None),
            )
            .limit(1)
        )

    async def last_invitation(
        self, program_id: str, patient_id: str
    ) -> ScreeningInvitation | None:
        return await self.session.scalar(
            select(ScreeningInvitation)
            .where(
                ScreeningInvitation.program_id == program_id,
                ScreeningInvitation.patient_id == patient_id,
            )
            .order_by(ScreeningInvitation.created_at.desc())
            .limit(1)
        )

    async def target_patients(
        self,
        *,
        sex: str | None,
        birth_from: date | None,
        birth_to: date | None,
        limit: int | None,
    ) -> list[Patient]:
        statement = (
            select(Patient)
            .where(Patient.status == "ACTIVE")
            .order_by(Patient.last_name, Patient.first_name)
        )
        if sex:
            statement = statement.where(Patient.sex == sex)
        if birth_from is not None:
            statement = statement.where(Patient.birth_date >= birth_from)
        if birth_to is not None:
            statement = statement.where(Patient.birth_date <= birth_to)
        if limit is not None:
            statement = statement.limit(limit)
        return list((await self.session.scalars(statement)).all())

    async def count_target(
        self, *, sex: str | None, birth_from: date | None, birth_to: date | None
    ) -> int:
        statement = (
            select(func.count(Patient.id))
            .select_from(Patient)
            .where(Patient.status == "ACTIVE")
        )
        if sex:
            statement = statement.where(Patient.sex == sex)
        if birth_from is not None:
            statement = statement.where(Patient.birth_date >= birth_from)
        if birth_to is not None:
            statement = statement.where(Patient.birth_date <= birth_to)
        return int(await self.session.scalar(statement) or 0)

    async def exclusion(self, exclusion_id: str) -> ScreeningExclusion | None:
        return await self.session.get(ScreeningExclusion, exclusion_id)

    async def add_exclusion(self, exclusion: ScreeningExclusion) -> None:
        self.session.add(exclusion)

    async def active_exclusion(
        self, program_id: str, patient_id: str, on: date
    ) -> ScreeningExclusion | None:
        return await self.session.scalar(
            select(ScreeningExclusion)
            .where(
                ScreeningExclusion.program_id == program_id,
                ScreeningExclusion.patient_id == patient_id,
                ScreeningExclusion.starts_on <= on,
                (ScreeningExclusion.ends_on.is_(None))
                | (ScreeningExclusion.ends_on >= on),
            )
            .limit(1)
        )

    async def exclusions(
        self,
        *,
        program_id: str | None,
        patient_id: str | None,
        active_on: date | None,
        limit: int,
    ) -> list[tuple[ScreeningExclusion, Patient]]:
        statement = (
            select(ScreeningExclusion, Patient)
            .join(Patient, Patient.id == ScreeningExclusion.patient_id)
            .order_by(ScreeningExclusion.starts_on.desc())
            .limit(limit)
        )
        if program_id:
            statement = statement.where(ScreeningExclusion.program_id == program_id)
        if patient_id:
            statement = statement.where(ScreeningExclusion.patient_id == patient_id)
        if active_on is not None:
            statement = statement.where(
                ScreeningExclusion.starts_on <= active_on,
                (ScreeningExclusion.ends_on.is_(None))
                | (ScreeningExclusion.ends_on >= active_on),
            )
        return [(row[0], row[1]) for row in (await self.session.execute(statement)).all()]

    async def status_values(self, program_id: str) -> dict[str, int]:
        rows = (
            await self.session.execute(
                select(ScreeningInvitation.status, func.count(ScreeningInvitation.id))
                .where(ScreeningInvitation.program_id == program_id)
                .group_by(ScreeningInvitation.status)
            )
        ).all()
        return {str(status): int(count) for status, count in rows}

    async def outcome_values(self, program_id: str) -> dict[str, int]:
        rows = (
            await self.session.execute(
                select(ScreeningInvitation.outcome, func.count(ScreeningInvitation.id))
                .where(
                    ScreeningInvitation.program_id == program_id,
                    ScreeningInvitation.outcome.is_not(None),
                )
                .group_by(ScreeningInvitation.outcome)
            )
        ).all()
        return {str(outcome): int(count) for outcome, count in rows}

    async def second_level_counts(self, program_id: str) -> tuple[int, int]:
        required = await self.session.scalar(
            select(func.count(ScreeningInvitation.id)).where(
                ScreeningInvitation.program_id == program_id,
                ScreeningInvitation.second_level_required.is_(True),
            )
        )
        done = await self.session.scalar(
            select(func.count(ScreeningInvitation.id)).where(
                ScreeningInvitation.program_id == program_id,
                ScreeningInvitation.second_level_required.is_(True),
                ScreeningInvitation.second_level_outcome.is_not(None),
            )
        )
        return int(required or 0), int(done or 0)
