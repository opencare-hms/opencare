# SPDX-License-Identifier: AGPL-3.0-or-later
"""Repository dei permessi di accesso d'emergenza (break-the-glass)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from opencare.db.models import BreakGlassGrant


class BreakGlassRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get(self, grant_id: str) -> BreakGlassGrant | None:
        return await self.session.get(BreakGlassGrant, grant_id)

    async def add(self, grant: BreakGlassGrant) -> BreakGlassGrant:
        self.session.add(grant)
        await self.session.flush()
        return grant

    async def active_for_patient(
        self, *, user_id: str, patient_id: str, now: datetime
    ) -> BreakGlassGrant | None:
        stmt = (
            select(BreakGlassGrant)
            .where(
                BreakGlassGrant.user_id == user_id,
                BreakGlassGrant.patient_id == patient_id,
                BreakGlassGrant.revoked_at.is_(None),
                BreakGlassGrant.expires_at > now,
            )
            .order_by(BreakGlassGrant.expires_at.desc())
            .limit(1)
        )
        return await self.session.scalar(stmt)

    async def list_grants(
        self,
        *,
        active: bool | None = None,
        user_id: str | None = None,
        patient_id: str | None = None,
        cursor: str | None = None,
        now: datetime,
        limit: int = 25,
    ) -> list[BreakGlassGrant]:
        stmt = select(BreakGlassGrant).order_by(BreakGlassGrant.id.desc()).limit(limit)
        if cursor:
            stmt = stmt.where(BreakGlassGrant.id < cursor)
        if user_id:
            stmt = stmt.where(BreakGlassGrant.user_id == user_id)
        if patient_id:
            stmt = stmt.where(BreakGlassGrant.patient_id == patient_id)
        if active is True:
            stmt = stmt.where(
                BreakGlassGrant.revoked_at.is_(None), BreakGlassGrant.expires_at > now
            )
        elif active is False:
            stmt = stmt.where(
                (BreakGlassGrant.revoked_at.is_not(None))
                | (BreakGlassGrant.expires_at <= now)
            )
        return list((await self.session.scalars(stmt)).all())
