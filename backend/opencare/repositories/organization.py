# SPDX-License-Identifier: AGPL-3.0-or-later
"""Repository delle strutture (organizzazioni)."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from opencare.db.models import Organization, User


class OrganizationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get(self, organization_id: str) -> Organization | None:
        return await self.session.get(Organization, organization_id)

    async def get_by_code(self, code: str) -> Organization | None:
        return await self.session.scalar(
            select(Organization).where(Organization.code == code)
        )

    async def first(self) -> Organization | None:
        return await self.session.scalar(select(Organization).order_by(Organization.id).limit(1))

    async def list_all(self) -> list[tuple[Organization, int]]:
        stmt = (
            select(Organization, func.count(User.id))
            .outerjoin(User, User.organization_id == Organization.id)
            .group_by(Organization.id)
            .order_by(Organization.code)
        )
        rows = (await self.session.execute(stmt)).all()
        return [(organization, int(count)) for organization, count in rows]

    async def add(self, organization: Organization) -> Organization:
        self.session.add(organization)
        await self.session.flush()
        return organization
