# SPDX-License-Identifier: AGPL-3.0-or-later
"""Schemi di amministrazione e configurazione."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class DepartmentCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=120)
    kind: str = Field(default="DEGENZA", max_length=32)
    is_er: bool = False
    is_operating_theatre: bool = False
    beds_count: int = Field(default=0, ge=0, le=1000)
    active: bool = True


class DepartmentUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=120)
    kind: str | None = Field(default=None, max_length=32)
    is_er: bool | None = None
    is_operating_theatre: bool | None = None
    beds_count: int | None = Field(default=None, ge=0, le=1000)
    active: bool | None = None


class RoomCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    department_id: str
    code: str = Field(min_length=1, max_length=32)
    name: str = Field(min_length=1, max_length=120)
    kind: str = Field(default="DEGENZA", max_length=32)
    capacity: int = Field(default=1, ge=1, le=50)
    active: bool = True


class RoomUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=120)
    kind: str | None = Field(default=None, max_length=32)
    capacity: int | None = Field(default=None, ge=1, le=50)
    active: bool | None = None


class BedCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    room_id: str
    code: str = Field(min_length=1, max_length=32)
    isolation_capable: bool = False


class BedUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: str | None = Field(default=None, pattern="^(FREE|BLOCKED)$")
    isolation_capable: bool | None = None
    block_reason: str | None = Field(default=None, max_length=500)


class ParameterSetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: str = Field(min_length=1, max_length=120)
    value: Any
    value_type: str = Field(default="string", max_length=24)
    description_key: str | None = Field(default=None, max_length=160)


class OrganizationUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, max_length=160)
    legal_name: str | None = Field(default=None, max_length=200)
    tax_code: str | None = Field(default=None, max_length=32)
    address: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=64)
    logo_path: str | None = Field(default=None, max_length=255)
    timezone: str | None = Field(default=None, max_length=64)
    default_locale: str | None = Field(default=None, max_length=8)


class DischargeTypeCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=2, max_length=32)
    name_key: str | None = Field(default=None, max_length=120)
    outcome: str = Field(default="HOME", max_length=24)
    sdo_code: str | None = Field(default=None, max_length=8)
    active: bool = True


class DischargeTypeUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name_key: str | None = Field(default=None, max_length=120)
    outcome: str | None = Field(default=None, max_length=24)
    sdo_code: str | None = Field(default=None, max_length=8)
    active: bool | None = None


class RoleCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=2, max_length=64)
    name_key: str | None = Field(default=None, max_length=120)
    description_key: str | None = Field(default=None, max_length=160)


class RoleUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name_key: str | None = Field(default=None, max_length=120)
    description_key: str | None = Field(default=None, max_length=160)


class RolePermissionsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    permissions: list[str] = Field(min_length=0, max_length=200)
