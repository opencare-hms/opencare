# SPDX-License-Identifier: AGPL-3.0-or-later
"""Accesso d'emergenza (break-the-glass)."""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from opencare.core.config import Settings
from opencare.core.errors import AppError
from opencare.core.ids import is_ulid, new_ulid
from opencare.core.timeutil import utcnow
from opencare.db.models import BreakGlassGrant
from opencare.domain import btg as rules
from opencare.domain.actor import Actor
from opencare.repositories.security import BreakGlassRepository
from opencare.services.audit import AuditService


class BreakGlassService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self.session = session
        self.settings = settings
        self.repo = BreakGlassRepository(session)
        self.audit = AuditService(session)

    async def request(
        self,
        *,
        actor: Actor,
        patient_id: str,
        reason: str,
        scope: str = rules.DEFAULT_SCOPE,
        duration_minutes: int | None = None,
    ) -> BreakGlassGrant:
        if not is_ulid(patient_id):
            raise AppError(422, "security.invalid_patient_id")

        duration = duration_minutes or min(30, self.settings.btg_max_duration_minutes)
        error = rules.reason_error(reason, self.settings.btg_reason_min_length)
        if error:
            raise AppError(
                422, error, {"min_length": self.settings.btg_reason_min_length}
            )
        error = rules.duration_error(duration, self.settings.btg_max_duration_minutes)
        if error:
            raise AppError(
                422, error, {"max_minutes": self.settings.btg_max_duration_minutes}
            )
        error = rules.scope_error(scope)
        if error:
            raise AppError(422, error, {"allowed": sorted(rules.VALID_SCOPES)})

        now = utcnow()
        grant = BreakGlassGrant(
            id=new_ulid(),
            user_id=actor.user_id or "",
            patient_id=patient_id,
            reason=reason.strip(),
            scope=scope,
            granted_at=now,
            expires_at=now + timedelta(minutes=duration),
            ip=actor.ip,
        )
        await self.repo.add(grant)
        await self.audit.record(
            action="security.btg.granted",
            entity="break_glass_grant",
            entity_id=grant.id,
            patient_id=patient_id,
            actor=actor,
            reason=grant.reason,
            break_glass_grant_id=grant.id,
        )
        await self.session.commit()
        return grant

    async def revoke(
        self,
        *,
        actor: Actor,
        grant_id: str,
        allow_others: bool = False,
    ) -> BreakGlassGrant:
        grant = await self.repo.get(grant_id)
        if grant is None:
            raise AppError(404, "security.btg_not_found")
        if grant.user_id != actor.user_id and not allow_others:
            raise AppError(403, "auth.forbidden", {"permission": "security.btg.request"})
        if grant.revoked_at is not None:
            return grant

        grant.revoked_at = utcnow()
        await self.audit.record(
            action="security.btg.revoked",
            entity="break_glass_grant",
            entity_id=grant.id,
            patient_id=grant.patient_id,
            actor=actor,
            break_glass_grant_id=grant.id,
        )
        await self.session.commit()
        return grant

    async def list_grants(
        self,
        *,
        active: bool | None = None,
        user_id: str | None = None,
        patient_id: str | None = None,
        cursor: str | None = None,
        limit: int = 25,
    ) -> list[BreakGlassGrant]:
        return await self.repo.list_grants(
            active=active,
            user_id=user_id,
            patient_id=patient_id,
            cursor=cursor,
            now=utcnow(),
            limit=min(limit, 100),
        )

    async def has_active_grant(self, *, user_id: str, patient_id: str) -> bool:
        grant = await self.repo.active_for_patient(
            user_id=user_id, patient_id=patient_id, now=utcnow()
        )
        return grant is not None

    @staticmethod
    def is_active(grant: BreakGlassGrant) -> bool:
        return rules.is_active(
            revoked_at=grant.revoked_at, expires_at=grant.expires_at, now=utcnow()
        )

