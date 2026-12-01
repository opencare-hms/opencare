# SPDX-License-Identifier: AGPL-3.0-or-later
"""Schemi della gestione strutture (organizzazioni)."""

from __future__ import annotations

from pydantic import BaseModel, Field


class StructureOut(BaseModel):
    id: str
    code: str
    name: str
    users_count: int = 0


class StructureCreateRequest(BaseModel):
    code: str = Field(min_length=2, max_length=16, pattern=r"^[A-Za-z0-9_-]+$")
    name: str = Field(min_length=2, max_length=160)
    admin_username: str = Field(min_length=3, max_length=64)
    admin_full_name: str = Field(min_length=2, max_length=160)
    password: str | None = Field(default=None, max_length=256)


class StructureCreatedResponse(BaseModel):
    structure: StructureOut
    admin_username: str
    temporary_password: str
