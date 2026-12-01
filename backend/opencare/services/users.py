# SPDX-License-Identifier: AGPL-3.0-or-later
"""Amministrazione utenti e ruoli."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from opencare.core.config import Settings
from opencare.core.errors import AppError
from opencare.core.security import (
    check_password_policy,
    generate_password,
    hash_password,
    is_valid_username,
    normalize_username,
)
from opencare.core.timeutil import utcnow
from opencare.db.models import User
from opencare.domain.actor import Actor
from opencare.repositories.organization import OrganizationRepository
from opencare.repositories.sessions import SessionRepository
from opencare.repositories.users import DepartmentRepository, RoleRepository, UserRepository
from opencare.services.audit import AuditService

_EDITABLE_FIELDS = {
    "full_name",
    "professional_role",
    "email",
    "phone",
    "license_number",
    "active",
}
_CREDENTIAL_FIELDS = {"email", "phone", "license_number"}


@dataclass(frozen=True)
class UserCreation:
    user: User
    temporary_password: str


class UserAdminService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self.session = session
        self.settings = settings
        self.users = UserRepository(session)
        self.roles = RoleRepository(session)
        self.departments = DepartmentRepository(session)
        self.sessions = SessionRepository(session)
        self.organizations = OrganizationRepository(session)
        self.audit = AuditService(session)

    async def get_or_404(
        self, user_id: str, *, organization_id: str | None = None
    ) -> User:
        user = await self.users.get(user_id)
        if user is None or (
            organization_id is not None and user.organization_id != organization_id
        ):
            raise AppError(404, "admin.user_not_found")
        return user

    async def list_users(
        self,
        *,
        organization_id: str | None = None,
        q: str | None = None,
        cursor: str | None = None,
        limit: int = 25,
    ) -> list[User]:
        organization = await self._organization(organization_id)
        return await self.users.list(
            organization_id=organization.id,
            q=q,
            cursor=cursor,
            limit=min(limit, 100),
        )

    async def create_user(
        self,
        *,
        actor: Actor,
        username: str,
        full_name: str,
        professional_role: str,
        password: str | None = None,
        email: str | None = None,
        phone: str | None = None,
        license_number: str | None = None,
        role_codes: Sequence[str] = (),
        department_ids: Sequence[str] = (),
        organization_id: str | None = None,
    ) -> UserCreation:
        normalized = normalize_username(username)
        if not is_valid_username(normalized):
            raise AppError(422, "admin.username_invalid", {"username": username})

        organization = await self._organization(organization_id)
        if await self.users.get_by_username(organization.id, normalized) is not None:
            raise AppError(409, "admin.username_taken", {"username": normalized})

        roles = await self._resolve_roles(role_codes)
        departments = await self._resolve_departments(department_ids)

        temp_password = password or generate_password()
        problem = check_password_policy(
            temp_password,
            username=normalized,
            min_length=self.settings.password_min_length,
        )
        if problem:
            raise AppError(422, problem, {"min_length": self.settings.password_min_length})

        user = User(
            organization_id=organization.id,
            username=normalized,
            full_name=full_name.strip(),
            password_hash=hash_password(temp_password),
            professional_role=professional_role.strip().upper(),
            active=True,
            must_change_password=True,
        )
        user.email = email
        user.phone = phone
        user.license_number = license_number
        user.roles = roles
        user.departments = departments
        await self.users.add(user)

        await self.audit.record(
            action="admin.user.created",
            entity="user",
            entity_id=user.id,
            actor=actor,
            reason=f"roles={','.join(sorted(role_codes))}",
        )
        await self.session.commit()
        return UserCreation(user=user, temporary_password=temp_password)

    async def update_user(
        self,
        *,
        actor: Actor,
        user_id: str,
        changes: Mapping[str, Any],
        organization_id: str | None = None,
    ) -> User:
        user = await self.get_or_404(user_id, organization_id=organization_id)
        unknown = set(changes) - _EDITABLE_FIELDS
        if unknown:
            raise AppError(422, "admin.field_not_editable", {"fields": sorted(unknown)})

        if changes.get("active") is False and user.active:
            await self._ensure_not_last_admin(user, reason="deactivate")
            user.active = False
            await self.sessions.revoke_all_for_user(
                user.id, reason="DEACTIVATED", now=utcnow()
            )
        elif changes.get("active") is True:
            user.active = True

        for field in ("full_name", "professional_role"):
            if field in changes and changes[field] is not None:
                value = str(changes[field]).strip()
                if field == "professional_role":
                    value = value.upper()
                setattr(user, field, value)

        for field in _CREDENTIAL_FIELDS:
            if field in changes:
                setattr(user, field, changes[field])

        await self.audit.record(
            action="admin.user.updated",
            entity="user",
            entity_id=user.id,
            actor=actor,
            reason=f"fields={','.join(sorted(changes))}",
        )
        await self.session.commit()
        return user

    async def set_roles(
        self,
        *,
        actor: Actor,
        user_id: str,
        role_codes: Sequence[str],
        organization_id: str | None = None,
    ) -> User:
        user = await self.get_or_404(user_id, organization_id=organization_id)
        roles = await self._resolve_roles(role_codes)
        current_codes = {role.code for role in user.roles}
        new_codes = {role.code for role in roles}
        if "admin" in current_codes and "admin" not in new_codes:
            await self._ensure_not_last_admin(user, reason="demote")
        user.roles = roles
        await self.audit.record(
            action="admin.user.roles_changed",
            entity="user",
            entity_id=user.id,
            actor=actor,
            reason=f"roles={','.join(sorted(new_codes))}",
        )
        await self.session.commit()
        return user

    async def reset_password(
        self, *, actor: Actor, user_id: str, organization_id: str | None = None
    ) -> str:
        user = await self.get_or_404(user_id, organization_id=organization_id)
        temp_password = generate_password()
        while (
            check_password_policy(
                temp_password,
                username=user.username,
                min_length=self.settings.password_min_length,
            )
            is not None
        ):
            temp_password = generate_password()

        user.password_hash = hash_password(temp_password)
        user.must_change_password = True
        user.failed_attempts = 0
        user.locked_until = None
        await self.sessions.revoke_all_for_user(user.id, reason="PASSWORD_RESET", now=utcnow())
        await self.audit.record(
            action="admin.user.password_reset",
            entity="user",
            entity_id=user.id,
            actor=actor,
        )
        await self.session.commit()
        return temp_password

    # -- interni ----------------------------------------------------------
    async def _organization(self, organization_id: str | None):
        organization = (
            await self.organizations.get(organization_id)
            if organization_id
            else await self.organizations.first()
        )
        if organization is None:
            raise AppError(500, "admin.organization_missing")
        return organization

    async def _resolve_roles(self, role_codes: Sequence[str]) -> list:
        codes = [code.strip() for code in role_codes if code and code.strip()]
        if len(set(codes)) != len(codes):
            raise AppError(422, "admin.role_duplicate")
        roles = await self.roles.get_by_codes(codes)
        found = {role.code for role in roles}
        missing = sorted(set(codes) - found)
        if missing:
            raise AppError(422, "admin.role_unknown", {"codes": missing})
        return roles

    async def _resolve_departments(self, department_ids: Sequence[str]) -> list:
        ids = [value for value in department_ids if value]
        if not ids:
            return []
        departments = await self.departments.get_many(ids)
        found = {department.id for department in departments}
        missing = sorted(set(ids) - found)
        if missing:
            raise AppError(422, "admin.department_unknown", {"ids": missing})
        return departments

    async def _ensure_not_last_admin(self, user: User, *, reason: str) -> None:
        is_admin = any(role.code == "admin" for role in user.roles)
        if not is_admin:
            return
        remaining = await self.users.count_active_admins(
            user.organization_id, exclude_user_id=user.id
        )
        if remaining == 0:
            raise AppError(409, "admin.last_admin", {"operation": reason})
