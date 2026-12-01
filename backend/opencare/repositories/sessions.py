# SPDX-License-Identifier: AGPL-3.0-or-later
"""Repository delle sessioni (refresh token)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from opencare.db.models import UserSession


class SessionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get(self, session_id: str) -> UserSession | None:
        return await self.session.get(UserSession, session_id)

    async def get_by_token_hash(self, token_hash: str) -> UserSession | None:
        return await self.session.scalar(
            select(UserSession).where(UserSession.refresh_token_hash == token_hash)
        )

    async def add(self, user_session: UserSession) -> UserSession:
        self.session.add(user_session)
        await self.session.flush()
        return user_session

    async def list_active(self, user_id: str, now: datetime) -> list[UserSession]:
        stmt = (
            select(UserSession)
            .where(
                UserSession.user_id == user_id,
                UserSession.revoked_at.is_(None),
                UserSession.expires_at > now,
            )
            .order_by(UserSession.issued_at.desc())
        )
        return list((await self.session.scalars(stmt)).all())

    async def revoke(self, user_session: UserSession, *, reason: str, now: datetime) -> None:
        if user_session.revoked_at is None:
            user_session.revoked_at = now
            user_session.revoked_reason = reason
            await self.session.flush()

    async def revoke_family(self, family_id: str, *, reason: str, now: datetime) -> int:
        result = await self.session.execute(
            update(UserSession)
            .where(UserSession.family_id == family_id, UserSession.revoked_at.is_(None))
            .values(revoked_at=now, revoked_reason=reason)
        )
        return int(result.rowcount or 0)

    async def revoke_all_for_user(
        self,
        user_id: str,
        *,
        reason: str,
        now: datetime,
        except_session_id: str | None = None,
    ) -> int:
        stmt = (
            update(UserSession)
            .where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))
            .values(revoked_at=now, revoked_reason=reason)
        )
        if except_session_id:
            stmt = stmt.where(UserSession.id != except_session_id)
        result = await self.session.execute(stmt)
        return int(result.rowcount or 0)
