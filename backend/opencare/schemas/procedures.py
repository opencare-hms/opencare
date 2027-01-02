# SPDX-License-Identifier: AGPL-3.0-or-later
"""Schemi delle prestazioni sanitarie."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class CatalogItemOut(BaseModel):
    id: str
    code: str
    name: str
    category: str
    tariff: Decimal
    active: bool


class CatalogPageOut(BaseModel):
    items: list[CatalogItemOut]
    total: int
    offset: int
    limit: int


class AdmissionProcedureCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    procedure_id: str = Field(min_length=1, max_length=26)
    performed_on: date | None = None
    quantity: int = Field(default=1, ge=1, le=999)
    notes: str | None = Field(default=None, max_length=2000)


class AdmissionProcedureOut(BaseModel):
    id: str
    admission_id: str
    procedure_id: str
    code: str
    name: str
    category: str
    tariff: Decimal
    quantity: int
    performed_on: date
    notes: str | None = None
    recorded_by: str
    recorded_by_name: str | None = None
    created_at: datetime
