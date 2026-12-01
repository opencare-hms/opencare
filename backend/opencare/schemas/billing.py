# SPDX-License-Identifier: AGPL-3.0-or-later
"""Schemi di fatturazione, cassa ed esenzioni."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from opencare.schemas.common import UtcDatetime


class PriceListCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=160)
    valid_from: date | None = None
    valid_to: date | None = None
    active: bool = True


class PriceListOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    code: str
    name: str
    valid_from: date | None
    valid_to: date | None
    active: bool


class PriceItemCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=2, max_length=32)
    description_key: str | None = Field(default=None, max_length=160)
    amount: Decimal = Field(ge=0)
    kind: str = Field(default="SERVICE", pattern="^(SERVICE|TICKET|DRUG|DEVICE|OTHER)$")
    ticket_applicable: bool = False


class PriceItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    price_list_id: str
    code: str
    description_key: str
    amount: float
    kind: str
    ticket_applicable: bool


class ExemptionCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=2, max_length=16)
    description_key: str | None = Field(default=None, max_length=160)
    active: bool = True


class ExemptionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    code: str
    description_key: str
    active: bool


class PatientExemptionCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    exemption_code_id: str
    valid_from: date | None = None
    valid_to: date | None = None
    document_id: str | None = None


class PatientExemptionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    patient_id: str
    exemption_code_id: str
    valid_from: date
    valid_to: date | None


class AgreementCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=160)
    discount_percent: Decimal = Field(default=0, ge=0, le=100)
    valid_from: date | None = None
    valid_to: date | None = None
    active: bool = True


class AgreementOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    code: str
    name: str
    discount_percent: float
    valid_from: date | None
    valid_to: date | None
    active: bool


class ChargeCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    patient_id: str
    encounter_id: str | None = None
    er_access_id: str | None = None
    price_list_id: str | None = None
    insurance_agreement_id: str | None = None


class ChargeOut(BaseModel):
    charge: dict[str, Any]
    patient: dict[str, Any]
    items: list[dict[str, Any]]
    payments: list[dict[str, Any]]
    invoice: dict[str, Any] | None


class ChargeItemCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    price_item_id: str | None = None
    description: str | None = Field(default=None, max_length=200)
    quantity: int = Field(default=1, ge=1, le=1000)
    unit_amount: Decimal | None = Field(default=None, ge=0)


class TicketCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    price_item_id: str


class PaymentCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    method: str = Field(pattern="^(CASH|CARD|POS|TRANSFER|REFUND)$")
    amount: Decimal
    notes: str | None = Field(default=None, max_length=1000)


class InvoiceCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    charge_id: str
    amount: Decimal | None = Field(default=None, gt=0)
    fiscal_data: dict[str, Any]
    document_id: str | None = None


class InvoiceOut(BaseModel):
    id: str
    number: str
    charge_id: str
    amount: float
    issued_at: UtcDatetime
    status: str


class CashSessionCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    opening_float: Decimal = Field(default=0, ge=0)


class CashSessionCloseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    counted_total: Decimal = Field(ge=0)
    notes: str | None = Field(default=None, max_length=1000)


class CashSessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    cashier_id: str
    opened_at: UtcDatetime
    closed_at: UtcDatetime | None
    opening_float: float
    counted_total: float | None
    expected_total: float | None
    difference: float | None
    status: str
