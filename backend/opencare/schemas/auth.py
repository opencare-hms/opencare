# SPDX-License-Identifier: AGPL-3.0-or-later
"""Schemi di autenticazione, sessioni e break-the-glass."""

from __future__ import annotations

from pydantic import BaseModel, Field

from opencare.db.models import BreakGlassGrant, User
from opencare.schemas.common import UtcDatetime
from opencare.schemas.users import DepartmentOut


class LoginRequest(BaseModel):
    structure_code: str = Field(min_length=2, max_length=16, pattern=r"^[A-Za-z0-9_-]+$")
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)


class StructureRef(BaseModel):
    id: str
    code: str
    name: str


class UserOut(BaseModel):
    id: str
    username: str
    full_name: str
    professional_role: str
    active: bool
    must_change_password: bool
    last_login_at: UtcDatetime | None = None
    roles: list[str] = Field(default_factory=list)
    permissions: list[str] = Field(default_factory=list)
    departments: list[DepartmentOut] = Field(default_factory=list)
    structure: StructureRef | None = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    csrf_token: str
    user: UserOut


class SessionOut(BaseModel):
    id: str
    issued_at: UtcDatetime
    expires_at: UtcDatetime
    ip: str | None = None
    user_agent: str | None = None
    current: bool = False


class PasswordChangeRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=1, max_length=256)


class BreakGlassRequest(BaseModel):
    patient_id: str = Field(min_length=1, max_length=64)
    reason: str = Field(min_length=1, max_length=2000)
    scope: str = Field(default="patient", max_length=32)
    duration_minutes: int | None = None


class BreakGlassOut(BaseModel):
    id: str
    user_id: str
    patient_id: str
    reason: str
    scope: str
    granted_at: UtcDatetime
    expires_at: UtcDatetime
    revoked_at: UtcDatetime | None = None
    active: bool
    ip: str | None = None


class BreakGlassAdminOut(BreakGlassOut):
    username: str | None = None
    full_name: str | None = None


def to_user_out(
    user: User, *, roles: list[str], permissions: list[str]
) -> UserOut:
    return UserOut(
        id=user.id,
        username=user.username,
        full_name=user.full_name,
        professional_role=user.professional_role,
        active=user.active,
        must_change_password=user.must_change_password,
        last_login_at=user.last_login_at,
        roles=sorted(roles),
        permissions=sorted(permissions),
        departments=[
            DepartmentOut(id=department.id, code=department.code, name=department.name)
            for department in user.departments
        ],
        structure=(
            StructureRef(
                id=user.organization.id,
                code=user.organization.code,
                name=user.organization.name,
            )
            if user.organization is not None
            else None
        ),
    )


def to_break_glass_out(grant: BreakGlassGrant, *, active: bool) -> BreakGlassOut:
    return BreakGlassOut(
        id=grant.id,
        user_id=grant.user_id,
        patient_id=grant.patient_id,
        reason=grant.reason,
        scope=grant.scope,
        granted_at=grant.granted_at,
        expires_at=grant.expires_at,
        revoked_at=grant.revoked_at,
        active=active,
        ip=grant.ip,
    )
