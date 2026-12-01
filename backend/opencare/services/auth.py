# SPDX-License-Identifier: AGPL-3.0-or-later
"""Autenticazione: login, rotazione dei refresh token, logout, password."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from opencare.core.config import Settings
from opencare.core.crypto import KeyRing
from opencare.core.errors import AppError
from opencare.core.ids import new_ulid
from opencare.core.security import (
    TokenError,
    check_password_policy,
    create_access_token,
    decode_access_token,
    generate_password,
    hash_password,
    hash_refresh_token,
    new_csrf_token,
    new_refresh_token,
    normalize_structure_code,
    normalize_username,
    refresh_expiry,
    secure_equals,
    verify_password,
)
from opencare.core.timeutil import utcnow
from opencare.db.models import User, UserSession
from opencare.domain.actor import Actor
from opencare.repositories.organization import OrganizationRepository
from opencare.repositories.sessions import SessionRepository
from opencare.repositories.users import RoleRepository, UserRepository
from opencare.services.audit import AuditService

# Hash di comodo per equalizzare il tempo di risposta quando l'utente non esiste.
_DUMMY_HASH = hash_password("OpenCare-timing-equalizer-2026")


@dataclass(frozen=True)
class IssuedSession:
    access_token: str
    expires_in: int
    refresh_token: str
    csrf_token: str
    user: User
    permissions: list[str]
    roles: list[str]


@dataclass(frozen=True)
class Authentication:
    user: User
    session: UserSession
    permissions: tuple[str, ...]
    roles: tuple[str, ...]

    def has(self, permission: str) -> bool:
        return permission in self.permissions

    @property
    def primary_role(self) -> str:
        return ",".join(self.roles)[:64] if self.roles else ""

    def actor(
        self,
        *,
        ip: str | None = None,
        user_agent: str | None = None,
        request_id: str | None = None,
    ) -> Actor:
        return Actor(
            user_id=self.user.id,
            role=self.primary_role,
            ip=ip,
            user_agent=user_agent,
            request_id=request_id,
        )


class AuthService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self.session = session
        self.settings = settings
        self.users = UserRepository(session)
        self.organizations = OrganizationRepository(session)
        self.sessions = SessionRepository(session)
        self.roles = RoleRepository(session)
        self.audit = AuditService(session)
        self._jwt_key = KeyRing.from_base64(settings.master_key.get_secret_value()).derive(
            "access-token"
        )

    # -- login ------------------------------------------------------------
    async def login(
        self,
        *,
        structure_code: str,
        username: str,
        password: str,
        ip: str | None = None,
        user_agent: str | None = None,
        request_id: str | None = None,
    ) -> IssuedSession:
        normalized = normalize_username(username)
        code = normalize_structure_code(structure_code)
        anonymous = Actor.anonymous(ip=ip, user_agent=user_agent, request_id=request_id)
        organization = await self.organizations.get_by_code(code)
        now = utcnow()

        if organization is None:
            verify_password(_DUMMY_HASH, password)
            await self.audit.record(
                action="auth.login.failed",
                entity="organization",
                entity_id=code,
                actor=anonymous,
                reason="unknown_structure",
            )
            await self.session.commit()
            raise AppError(401, "auth.structure_unknown")

        user = await self.users.get_by_username(organization.id, normalized)

        if user is None:
            verify_password(_DUMMY_HASH, password)
            await self.audit.record(
                action="auth.login.failed",
                entity="user",
                entity_id=normalized,
                actor=anonymous,
                reason="unknown_username",
            )
            await self.session.commit()
            raise AppError(401, "auth.invalid_credentials")

        if not user.active:
            await self.audit.record(
                action="auth.login.failed",
                entity="user",
                entity_id=user.id,
                actor=anonymous,
                reason="account_disabled",
            )
            await self.session.commit()
            raise AppError(403, "auth.account_disabled")

        if user.locked_until is not None and user.locked_until > now:
            await self.audit.record(
                action="auth.login.locked",
                entity="user",
                entity_id=user.id,
                actor=anonymous,
                reason="lockout_active",
            )
            await self.session.commit()
            raise AppError(
                429,
                "auth.account_locked",
                {"retry_at": f"{user.locked_until.isoformat()}Z"},
            )

        valid, needs_rehash = verify_password(user.password_hash, password)
        if not valid:
            user.failed_attempts += 1
            if user.failed_attempts >= self.settings.login_max_attempts:
                user.failed_attempts = 0
                user.locked_until = now + timedelta(minutes=self.settings.login_lockout_minutes)
            await self.audit.record(
                action="auth.login.failed",
                entity="user",
                entity_id=user.id,
                actor=anonymous,
                reason="invalid_password",
            )
            await self.session.commit()
            raise AppError(401, "auth.invalid_credentials")

        user.failed_attempts = 0
        user.locked_until = None
        user.last_login_at = now
        if needs_rehash:
            user.password_hash = hash_password(password)

        issued = await self._issue_session(
            user, ip=ip, user_agent=user_agent, now=now
        )
        await self.audit.record(
            action="auth.login.succeeded",
            entity="user",
            entity_id=user.id,
            actor=Actor(
                user_id=user.id,
                role=",".join(issued.roles)[:64],
                ip=ip,
                user_agent=user_agent,
                request_id=request_id,
            ),
        )
        await self.session.commit()
        return issued

    # -- refresh ----------------------------------------------------------
    async def refresh(
        self,
        *,
        refresh_token: str | None,
        csrf_header: str | None,
        csrf_cookie: str | None,
        ip: str | None = None,
        user_agent: str | None = None,
        request_id: str | None = None,
    ) -> IssuedSession:
        anonymous = Actor.anonymous(ip=ip, user_agent=user_agent, request_id=request_id)
        if not secure_equals(csrf_header, csrf_cookie):
            raise AppError(403, "auth.csrf_invalid")
        if not refresh_token:
            raise AppError(401, "auth.invalid_refresh")

        row = await self.sessions.get_by_token_hash(hash_refresh_token(refresh_token))
        now = utcnow()
        if row is None:
            await self.audit.record(
                action="auth.refresh.failed",
                entity="user_session",
                actor=anonymous,
                reason="unknown_token",
            )
            await self.session.commit()
            raise AppError(401, "auth.invalid_refresh")

        if row.revoked_at is not None:
            reuse = row.revoked_reason == "ROTATED"
            if reuse:
                await self.sessions.revoke_family(
                    row.family_id, reason="REUSE_DETECTED", now=now
                )
            await self.audit.record(
                action="auth.refresh.reuse_detected" if reuse else "auth.refresh.failed",
                entity="user_session",
                entity_id=row.id,
                actor=Actor(
                    user_id=row.user_id,
                    ip=ip,
                    user_agent=user_agent,
                    request_id=request_id,
                ),
                reason="rotated_token_reuse" if reuse else (row.revoked_reason or "revoked"),
            )
            await self.session.commit()
            raise AppError(401, "auth.refresh_reused" if reuse else "auth.session_revoked")

        if row.expires_at <= now:
            await self.sessions.revoke(row, reason="EXPIRED", now=now)
            await self.audit.record(
                action="auth.refresh.failed",
                entity="user_session",
                entity_id=row.id,
                actor=Actor(
                    user_id=row.user_id,
                    ip=ip,
                    user_agent=user_agent,
                    request_id=request_id,
                ),
                reason="expired",
            )
            await self.session.commit()
            raise AppError(401, "auth.session_expired")

        user = await self.users.get(row.user_id)
        if user is None or not user.active:
            await self.sessions.revoke(row, reason="USER_DISABLED", now=now)
            await self.session.commit()
            raise AppError(403, "auth.account_disabled")

        await self.sessions.revoke(row, reason="ROTATED", now=now)
        issued = await self._issue_session(
            user,
            ip=ip,
            user_agent=user_agent,
            now=now,
            family_id=row.family_id,
        )
        await self.session.commit()
        return issued

    # -- logout e sessioni ------------------------------------------------
    async def logout(
        self,
        *,
        authentication: Authentication,
        ip: str | None = None,
        user_agent: str | None = None,
        request_id: str | None = None,
    ) -> None:
        await self.sessions.revoke(
            authentication.session, reason="LOGOUT", now=utcnow()
        )
        await self.audit.record(
            action="auth.logout",
            entity="user_session",
            entity_id=authentication.session.id,
            actor=authentication.actor(ip=ip, user_agent=user_agent, request_id=request_id),
        )
        await self.session.commit()

    async def list_sessions(self, user_id: str) -> list[UserSession]:
        return await self.sessions.list_active(user_id, utcnow())

    async def revoke_session(
        self,
        *,
        authentication: Authentication,
        session_id: str,
        ip: str | None = None,
        user_agent: str | None = None,
        request_id: str | None = None,
    ) -> None:
        row = await self.sessions.get(session_id)
        if row is None or row.user_id != authentication.user.id:
            raise AppError(404, "auth.session_not_found")
        await self.sessions.revoke(row, reason="USER_REVOKED", now=utcnow())
        await self.audit.record(
            action="auth.session.revoked",
            entity="user_session",
            entity_id=row.id,
            actor=authentication.actor(ip=ip, user_agent=user_agent, request_id=request_id),
        )
        await self.session.commit()

    # -- password ---------------------------------------------------------
    async def change_password(
        self,
        *,
        authentication: Authentication,
        current_password: str,
        new_password: str,
        ip: str | None = None,
        user_agent: str | None = None,
        request_id: str | None = None,
    ) -> None:
        user = authentication.user
        valid, _ = verify_password(user.password_hash, current_password)
        if not valid:
            raise AppError(422, "auth.current_password_invalid")
        problem = check_password_policy(
            new_password,
            username=user.username,
            min_length=self.settings.password_min_length,
        )
        if problem:
            raise AppError(422, problem, {"min_length": self.settings.password_min_length})
        if verify_password(user.password_hash, new_password)[0]:
            raise AppError(422, "auth.password_unchanged")

        now = utcnow()
        user.password_hash = hash_password(new_password)
        user.must_change_password = False
        revoked = await self.sessions.revoke_all_for_user(
            user.id,
            reason="PASSWORD_CHANGED",
            now=now,
            except_session_id=authentication.session.id,
        )
        await self.audit.record(
            action="auth.password.changed",
            entity="user",
            entity_id=user.id,
            actor=authentication.actor(ip=ip, user_agent=user_agent, request_id=request_id),
            reason=f"revoked_sessions={revoked}",
        )
        await self.session.commit()

    # -- risoluzione dell'access token ------------------------------------
    async def resolve_access_token(self, token: str) -> Authentication:
        try:
            payload = decode_access_token(token, self._jwt_key)
        except TokenError as exc:
            code = "auth.session_expired" if exc.reason == "expired" else "auth.invalid_token"
            raise AppError(401, code) from exc

        session_id = str(payload.get("sid", ""))
        subject = str(payload.get("sub", ""))
        row = await self.sessions.get(session_id)
        now = utcnow()
        if row is None or row.user_id != subject:
            raise AppError(401, "auth.invalid_token")
        if row.revoked_at is not None:
            raise AppError(401, "auth.session_revoked")
        if row.expires_at <= now:
            raise AppError(401, "auth.session_expired")

        user = await self.users.get(subject)
        if user is None or not user.active:
            raise AppError(403, "auth.account_disabled")

        permissions = await self.roles.permission_codes_for_user(user.id)
        roles = tuple(sorted(role.code for role in user.roles))
        return Authentication(
            user=user,
            session=row,
            permissions=tuple(permissions),
            roles=roles,
        )

    # -- interni ----------------------------------------------------------
    async def _issue_session(
        self,
        user: User,
        *,
        ip: str | None,
        user_agent: str | None,
        now,
        family_id: str | None = None,
    ) -> IssuedSession:
        permissions = await self.roles.permission_codes_for_user(user.id)
        role_codes = sorted(role.code for role in user.roles)
        raw_refresh = new_refresh_token()
        row = UserSession(
            id=new_ulid(),
            user_id=user.id,
            refresh_token_hash=hash_refresh_token(raw_refresh),
            family_id=family_id or new_ulid(),
            issued_at=now,
            expires_at=refresh_expiry(self.settings.refresh_token_ttl_days, now=now),
            ip=(ip or "")[:64] or None,
            user_agent=(user_agent or "")[:255] or None,
        )
        await self.sessions.add(row)
        token, expires_in = create_access_token(
            key=self._jwt_key,
            subject=user.id,
            session_id=row.id,
            roles=role_codes,
            permissions=permissions,
            ttl_minutes=self.settings.access_token_ttl_minutes,
        )
        return IssuedSession(
            access_token=token,
            expires_in=expires_in,
            refresh_token=raw_refresh,
            csrf_token=new_csrf_token(),
            user=user,
            permissions=permissions,
            roles=role_codes,
        )


def temporary_password(settings: Settings, username: str) -> str:
    while True:
        candidate = generate_password()
        if check_password_policy(
            candidate, username=username, min_length=settings.password_min_length
        ) is None:
            return candidate
