# SPDX-License-Identifier: AGPL-3.0-or-later
"""Repository di utenti, ruoli, permessi e reparti."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from opencare.db.models import (
    Department,
    Permission,
    Role,
    User,
    role_permissions,
    user_roles,
)


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get(self, user_id: str) -> User | None:
        return await self.session.get(User, user_id)

    async def get_by_username(self, organization_id: str, username: str) -> User | None:
        return await self.session.scalar(
            select(User).where(
                User.organization_id == organization_id,
                User.username == username,
            )
        )

    async def find_by_username(self, username: str) -> list[User]:
        """Utenti con quel nome in tutte le strutture (al massimo due)."""
        return list(
            (
                await self.session.scalars(
                    select(User).where(User.username == username).limit(2)
                )
            ).all()
        )

    async def add(self, user: User) -> User:
        self.session.add(user)
        await self.session.flush()
        return user

    async def count_active_admins(
        self, organization_id: str, *, exclude_user_id: str | None = None
    ) -> int:
        stmt = (
            select(func.count(func.distinct(User.id)))
            .join(user_roles, user_roles.c.user_id == User.id)
            .join(Role, Role.id == user_roles.c.role_id)
            .where(
                Role.code == "admin",
                User.active.is_(True),
                User.organization_id == organization_id,
            )
        )
        if exclude_user_id:
            stmt = stmt.where(User.id != exclude_user_id)
        return int(await self.session.scalar(stmt) or 0)

    async def list(
        self,
        *,
        organization_id: str,
        q: str | None = None,
        cursor: str | None = None,
        limit: int = 25,
    ) -> list[User]:
        stmt = (
            select(User)
            .where(User.organization_id == organization_id)
            .order_by(User.id.desc())
            .limit(limit)
        )
        if cursor:
            stmt = stmt.where(User.id < cursor)
        if q:
            pattern = f"%{q.strip().casefold()}%"
            stmt = stmt.where(
                or_(
                    User.username.like(pattern),
                    func.lower(User.full_name).like(pattern),
                )
            )
        return list((await self.session.scalars(stmt)).all())


class RoleRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_code(self, code: str) -> Role | None:
        return await self.session.scalar(select(Role).where(Role.code == code))

    async def get_by_codes(self, codes: Sequence[str]) -> list[Role]:
        if not codes:
            return []
        return list(
            (await self.session.scalars(select(Role).where(Role.code.in_(list(codes))))).all()
        )

    async def list_all(self) -> list[Role]:
        return list((await self.session.scalars(select(Role).order_by(Role.code))).all())

    async def list_permissions(self) -> list[Permission]:
        return list(
            (await self.session.scalars(select(Permission).order_by(Permission.code))).all()
        )

    async def permission_codes_for_user(self, user_id: str) -> list[str]:
        stmt = (
            select(Permission.code)
            .join(role_permissions, role_permissions.c.permission_id == Permission.id)
            .join(user_roles, user_roles.c.role_id == role_permissions.c.role_id)
            .where(user_roles.c.user_id == user_id)
            .distinct()
            .order_by(Permission.code)
        )
        return list((await self.session.scalars(stmt)).all())


class DepartmentRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_active(self) -> list[Department]:
        stmt = (
            select(Department)
            .where(Department.active.is_(True))
            .order_by(Department.name)
        )
        return list((await self.session.scalars(stmt)).all())

    async def get_many(self, ids: Sequence[str]) -> list[Department]:
        if not ids:
            return []
        result = await self.session.scalars(
            select(Department).where(Department.id.in_(list(ids)))
        )
        return list(result.all())
