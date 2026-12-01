# SPDX-License-Identifier: AGPL-3.0-or-later
"""Schemi di farmacia e magazzino."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from opencare.schemas.common import UtcDatetime


class SupplierCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=2, max_length=160)
    vat_number: str | None = Field(default=None, max_length=32)
    email: str | None = Field(default=None, max_length=200)
    phone: str | None = Field(default=None, max_length=40)


class SupplierOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    vat_number: str | None
    active: bool


class ItemCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=200)
    kind: str = Field(default="DRUG", pattern="^(DRUG|DEVICE|SUPPLY|REAGENT)$")
    unit: str = Field(default="PZ", max_length=24)
    atc_code: str | None = Field(default=None, max_length=16)
    controlled_drug: bool = False


class ItemUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=200)
    kind: str | None = Field(default=None, pattern="^(DRUG|DEVICE|SUPPLY|REAGENT)$")
    unit: str | None = Field(default=None, max_length=24)
    atc_code: str | None = Field(default=None, max_length=16)
    controlled_drug: bool | None = None
    active: bool | None = None


class ItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    code: str
    name: str
    kind: str
    unit: str
    atc_code: str | None
    controlled_drug: bool
    active: bool


class LotCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    item_id: str
    lot_number: str = Field(min_length=1, max_length=48)
    expiry_date: date
    quantity: int = Field(gt=0, le=1_000_000)
    unit_cost: Decimal | None = Field(default=None, ge=0)
    supplier_id: str | None = None
    reference_document: str | None = Field(default=None, max_length=80)


class LotOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    item_id: str
    lot_number: str
    expiry_date: date
    quantity_received: int
    unit_cost: Decimal | None
    supplier_id: str | None
    status: str


class MovementCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    item_id: str
    movement_type: str = Field(
        pattern=(
            "^(RECEIPT|ISSUE_DEPARTMENT|ISSUE_PATIENT|ISSUE_ER|RETURN|"
            "DISPOSAL_EXPIRED|ADJUSTMENT_INVENTORY)$"
        )
    )
    quantity: int = Field(ge=-1_000_000, le=1_000_000)
    lot_id: str | None = None
    department_id: str | None = None
    patient_id: str | None = None
    er_access_id: str | None = None
    reason: str | None = Field(default=None, max_length=1000)
    reference_document: str | None = Field(default=None, max_length=80)


class MovementOut(BaseModel):
    id: str
    item_id: str
    item_code: str
    item_name: str
    movement_type: str
    quantity: int
    signed_quantity: int
    lot_id: str | None
    to_department_id: str | None
    to_patient_id: str | None
    er_access_id: str | None
    reason: str | None
    occurred_at: UtcDatetime
    reference_document: str | None


class StockOut(BaseModel):
    department_id: str | None
    rows: list[dict[str, Any]]


class ThresholdCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    item_id: str
    department_id: str | None = None
    min_quantity: int = Field(ge=0, le=1_000_000)
    reorder_quantity: int | None = Field(default=None, ge=0, le=1_000_000)


class ThresholdOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    item_id: str
    department_id: str | None
    min_quantity: int
    reorder_quantity: int | None


class KitItemRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    item_id: str
    required_quantity: int = Field(ge=1, le=10_000)


class KitCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=160)
    department_id: str | None = None
    items: list[KitItemRequest] = Field(default_factory=list, max_length=100)


class KitCheckRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    complete: bool
    discrepancies: str | None = Field(default=None, max_length=2000)
    signature_capture_id: str | None = None


class KitSummaryOut(BaseModel):
    id: str
    code: str
    name: str
    department_id: str | None
    last_checked_at: UtcDatetime | None
    complete: bool
    last_check_at: UtcDatetime | None


class KitDetailOut(BaseModel):
    kit: dict[str, Any]
    items: list[dict[str, Any]]
    checks: list[dict[str, Any]]


class AlertsOut(BaseModel):
    generated_at: UtcDatetime
    lots: list[dict[str, Any]]
    low_stock: list[dict[str, Any]]
    kits: list[dict[str, Any]]
    total_value_central: float


class ConsumptionRowOut(BaseModel):
    to_department_id: str | None
    code: str
    name: str
    unit: str
    quantity: int
