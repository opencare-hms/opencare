# SPDX-License-Identifier: AGPL-3.0-or-later
"""Gestione delle strutture: elenco e creazione con il primo account di setup.

La struttura ``SETUP01`` (Admin Setup) è l'unica abilitata a creare altre
strutture; ogni struttura creata nasce con un amministratore locale che potrà
gestire i propri utenti.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from opencare.core.config import Settings
from opencare.core.errors import AppError
from opencare.core.ids import new_ulid
from opencare.core.security import (
    check_password_policy,
    generate_password,
    hash_password,
    is_valid_username,
    normalize_structure_code,
    normalize_username,
)
from opencare.db.models import Organization, User
from opencare.domain.actor import Actor
from opencare.repositories.organization import OrganizationRepository
from opencare.repositories.users import RoleRepository, UserRepository
from opencare.services.audit import AuditService
from opencare.services.seed import SETUP_STRUCTURE_CODE, SETUP_STRUCTURE_NAME

STRUCTURE_CODE_RE = re.compile(r"^[A-Z0-9_-]{2,16}$")


@dataclass(frozen=True)
class StructureCreation:
    structure: Organization
    admin: User
    temporary_password: str


class StructureService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self.session = session
        self.settings = settings
        self.organizations = OrganizationRepository(session)
        self.users = UserRepository(session)
        self.roles = RoleRepository(session)
        self.audit = AuditService(session)

    async def list_structures(self) -> list[tuple[Organization, int]]:
        return await self.organizations.list_all()

    async def create_structure(
        self,
        *,
        actor: Actor,
        code: str,
        name: str,
        admin_username: str,
        admin_full_name: str,
        password: str | None = None,
    ) -> StructureCreation:
        normalized_code = normalize_structure_code(code)
        if not STRUCTURE_CODE_RE.match(normalized_code):
            raise AppError(422, "admin.structure_code_invalid", {"code": code})
        if await self.organizations.get_by_code(normalized_code) is not None:
            raise AppError(
                409, "admin.structure_code_taken", {"code": normalized_code}
            )

        normalized_username = normalize_username(admin_username)
        if not is_valid_username(normalized_username):
            raise AppError(422, "admin.username_invalid", {"username": admin_username})

        admin_role = await self.roles.get_by_code("admin")
        if admin_role is None:
            raise AppError(500, "admin.role_missing", {"role": "admin"})

        temporary_password = password or generate_password()
        problem = check_password_policy(
            temporary_password,
            username=normalized_username,
            min_length=self.settings.password_min_length,
        )
        if problem:
            raise AppError(422, problem, {"min_length": self.settings.password_min_length})

        structure = Organization(
            id=new_ulid(),
            code=normalized_code,
            name=name.strip(),
            timezone=self.settings.timezone,
            default_locale=self.settings.default_locale,
        )
        await self.organizations.add(structure)

        admin = User(
            organization_id=structure.id,
            username=normalized_username,
            full_name=admin_full_name.strip(),
            password_hash=hash_password(temporary_password),
            professional_role="AMMINISTRATIVO",
            active=True,
            must_change_password=True,
        )
        admin.roles = [admin_role]
        await self.users.add(admin)

        await self.audit.record(
            action="admin.structure.created",
            entity="organization",
            entity_id=structure.id,
            actor=actor,
            reason=f"code={normalized_code}",
        )
        await self.session.commit()
        return StructureCreation(
            structure=structure,
            admin=admin,
            temporary_password=temporary_password,
        )


def is_setup_structure(organization: Organization | None) -> bool:
    return organization is not None and organization.code == SETUP_STRUCTURE_CODE


__all__ = [
    "SETUP_STRUCTURE_CODE",
    "SETUP_STRUCTURE_NAME",
    "StructureCreation",
    "StructureService",
    "is_setup_structure",
]
