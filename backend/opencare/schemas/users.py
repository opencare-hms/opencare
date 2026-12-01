# SPDX-License-Identifier: AGPL-3.0-or-later
"""Schemi di amministrazione utenti, ruoli e reparti."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from opencare.db.models import User
from opencare.schemas.common import UtcDatetime


class DepartmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    code: str
    name: str


class UserAdminOut(BaseModel):
    id: str
    username: str
    full_name: str
    professional_role: str
    email: str | None = None
    phone: str | None = None
    license_number: str | None = None
    active: bool
    must_change_password: bool
    last_login_at: UtcDatetime | None = None
    locked_until: UtcDatetime | None = None
    roles: list[str] = Field(default_factory=list)
    departments: list[DepartmentOut] = Field(default_factory=list)
    created_at: UtcDatetime | None = None
    updated_at: UtcDatetime | None = None


class UserCreateRequest(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    full_name: str = Field(min_length=2, max_length=160)
    professional_role: str = Field(min_length=2, max_length=64)
    password: str | None = Field(default=None, max_length=256)
    email: str | None = Field(default=None, max_length=254)
    phone: str | None = Field(default=None, max_length=64)
    license_number: str | None = Field(default=None, max_length=64)
    role_codes: list[str] = Field(default_factory=list)
    department_ids: list[str] = Field(default_factory=list)


class UserUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=160)
    professional_role: str | None = Field(default=None, min_length=2, max_length=64)
    email: str | None = Field(default=None, max_length=254)
    phone: str | None = Field(default=None, max_length=64)
    license_number: str | None = Field(default=None, max_length=64)
    active: bool | None = None


class RolesUpdateRequest(BaseModel):
    role_codes: list[str] = Field(default_factory=list)


class UserCreatedResponse(BaseModel):
    user: UserAdminOut
    temporary_password: str


class PasswordResetResponse(BaseModel):
    user_id: str
    temporary_password: str


class RoleOut(BaseModel):
    code: str
    name_key: str
    description_key: str | None = None
    is_system: bool
    permissions: list[str] = Field(default_factory=list)


class PermissionOut(BaseModel):
    code: str
    module: str
    description_key: str | None = None


def to_user_admin_out(user: User) -> UserAdminOut:
    return UserAdminOut(
        id=user.id,
        username=user.username,
        full_name=user.full_name,
        professional_role=user.professional_role,
        email=user.email,
        phone=user.phone,
        license_number=user.license_number,
        active=user.active,
        must_change_password=user.must_change_password,
        last_login_at=user.last_login_at,
        locked_until=user.locked_until,
        roles=sorted(role.code for role in user.roles),
        departments=[
            DepartmentOut(id=department.id, code=department.code, name=department.name)
            for department in user.departments
        ],
        created_at=user.created_at,
        updated_at=user.updated_at,
    )
