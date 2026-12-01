# SPDX-License-Identifier: AGPL-3.0-or-later
"""Modelli di fatturazione, cassa, esenzioni e convenzioni (migrazione 0012)."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from opencare.core.ids import new_ulid
from opencare.core.timeutil import utcnow
from opencare.db.base import Base, TimestampMixin
from opencare.db.types import EncryptedString
from opencare.domain import enums

_MONEY = Numeric(12, 2)


class ExemptionCode(Base, TimestampMixin):
    __tablename__ = "exemption_codes"
    __table_args__ = (UniqueConstraint("code", name="uq_exemption_codes_code"),)

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    code: Mapped[str] = mapped_column(String(16), nullable=False)
    description_key: Mapped[str] = mapped_column(String(160), nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class PatientExemption(Base, TimestampMixin):
    __tablename__ = "patient_exemptions"
    __table_args__ = (
        Index("ix_patient_exemptions_patient", "patient_id", "valid_from"),
        CheckConstraint("valid_to IS NULL OR valid_to >= valid_from", name="period"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    patient_id: Mapped[str] = mapped_column(
        ForeignKey("patients.id", ondelete="CASCADE"), nullable=False
    )
    exemption_code_id: Mapped[str] = mapped_column(
        ForeignKey("exemption_codes.id", ondelete="RESTRICT"), nullable=False
    )
    valid_from: Mapped[date] = mapped_column(Date, nullable=False)
    valid_to: Mapped[date | None] = mapped_column(Date)
    document_id: Mapped[str | None] = mapped_column(
        ForeignKey("clinical_documents.id", ondelete="SET NULL")
    )
    created_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )


class InsuranceAgreement(Base, TimestampMixin):
    __tablename__ = "insurance_agreements"
    __table_args__ = (UniqueConstraint("code", name="uq_insurance_agreements_code"),)

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    discount_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0, nullable=False)
    valid_from: Mapped[date | None] = mapped_column(Date)
    valid_to: Mapped[date | None] = mapped_column(Date)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class PriceList(Base, TimestampMixin):
    __tablename__ = "price_lists"
    __table_args__ = (UniqueConstraint("code", name="uq_price_lists_code"),)

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    valid_from: Mapped[date | None] = mapped_column(Date)
    valid_to: Mapped[date | None] = mapped_column(Date)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class PriceItem(Base, TimestampMixin):
    __tablename__ = "price_items"
    __table_args__ = (
        UniqueConstraint("price_list_id", "code", name="uq_price_items_code"),
        CheckConstraint("amount >= 0", name="amount_positive"),
        CheckConstraint(
            enums.sql_in("kind", ("SERVICE", "TICKET", "DRUG", "DEVICE", "OTHER")),
            name="kind",
        ),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    price_list_id: Mapped[str] = mapped_column(
        ForeignKey("price_lists.id", ondelete="CASCADE"), nullable=False
    )
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    description_key: Mapped[str] = mapped_column(String(160), nullable=False)
    amount: Mapped[Decimal] = mapped_column(_MONEY, nullable=False)
    kind: Mapped[str] = mapped_column(String(12), default="SERVICE", nullable=False)
    ticket_applicable: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class Charge(Base, TimestampMixin):
    __tablename__ = "charges"
    __table_args__ = (
        CheckConstraint(enums.sql_in("status", ("OPEN", "CLOSED", "VOID")), name="status"),
        Index("ix_charges_patient", "patient_id", "opened_at"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    patient_id: Mapped[str] = mapped_column(
        ForeignKey("patients.id", ondelete="RESTRICT"), nullable=False
    )
    encounter_id: Mapped[str | None] = mapped_column(
        ForeignKey("encounters.id", ondelete="SET NULL")
    )
    er_access_id: Mapped[str | None] = mapped_column(
        ForeignKey("er_accesses.id", ondelete="SET NULL")
    )
    price_list_id: Mapped[str | None] = mapped_column(
        ForeignKey("price_lists.id", ondelete="SET NULL")
    )
    insurance_agreement_id: Mapped[str | None] = mapped_column(
        ForeignKey("insurance_agreements.id", ondelete="SET NULL")
    )
    status: Mapped[str] = mapped_column(String(8), default="OPEN", nullable=False)
    total_amount: Mapped[Decimal] = mapped_column(_MONEY, default=0, nullable=False)
    paid_amount: Mapped[Decimal] = mapped_column(_MONEY, default=0, nullable=False)
    opened_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )


class ChargeItem(Base, TimestampMixin):
    __tablename__ = "charge_items"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="quantity_positive"),
        Index("ix_charge_items_charge", "charge_id"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    charge_id: Mapped[str] = mapped_column(
        ForeignKey("charges.id", ondelete="CASCADE"), nullable=False
    )
    price_item_id: Mapped[str | None] = mapped_column(
        ForeignKey("price_items.id", ondelete="SET NULL")
    )
    description: Mapped[str] = mapped_column(String(200), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    unit_amount: Mapped[Decimal] = mapped_column(_MONEY, nullable=False)
    amount: Mapped[Decimal] = mapped_column(_MONEY, nullable=False)
    ticket_exempt: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    exemption_code_id: Mapped[str | None] = mapped_column(
        ForeignKey("exemption_codes.id", ondelete="SET NULL")
    )


class Payment(Base):
    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint(
            enums.sql_in("method", ("CASH", "CARD", "POS", "TRANSFER", "REFUND")),
            name="method",
        ),
        CheckConstraint("amount <> 0", name="amount_nonzero"),
        Index("ix_payments_charge", "charge_id", "paid_at"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    charge_id: Mapped[str] = mapped_column(
        ForeignKey("charges.id", ondelete="RESTRICT"), nullable=False
    )
    method: Mapped[str] = mapped_column(String(12), nullable=False)
    amount: Mapped[Decimal] = mapped_column(_MONEY, nullable=False)
    paid_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    cash_session_id: Mapped[str | None] = mapped_column(
        ForeignKey("cash_sessions.id", ondelete="SET NULL")
    )
    receipt_number: Mapped[str | None] = mapped_column(String(32))
    received_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    notes_enc: Mapped[str | None] = mapped_column(EncryptedString(aad="payments.notes"))


class Invoice(Base, TimestampMixin):
    __tablename__ = "invoices"
    __table_args__ = (
        UniqueConstraint("charge_id", name="uq_invoices_charge"),
        UniqueConstraint("number", name="uq_invoices_number"),
        CheckConstraint(enums.sql_in("status", ("ISSUED", "VOID")), name="status"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    charge_id: Mapped[str] = mapped_column(
        ForeignKey("charges.id", ondelete="RESTRICT"), nullable=False
    )
    number: Mapped[str] = mapped_column(String(32), nullable=False)
    fiscal_data_json_enc: Mapped[str] = mapped_column(
        EncryptedString(aad="invoices.fiscal_data"), nullable=False
    )
    amount: Mapped[Decimal] = mapped_column(_MONEY, nullable=False)
    issued_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    document_id: Mapped[str | None] = mapped_column(
        ForeignKey("clinical_documents.id", ondelete="SET NULL")
    )
    status: Mapped[str] = mapped_column(String(8), default="ISSUED", nullable=False)


class CashSession(Base, TimestampMixin):
    __tablename__ = "cash_sessions"
    __table_args__ = (
        CheckConstraint(enums.sql_in("status", ("OPEN", "CLOSED")), name="status"),
        Index("ix_cash_sessions_cashier", "cashier_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    cashier_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    opened_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime)
    opening_float: Mapped[Decimal] = mapped_column(_MONEY, default=0, nullable=False)
    counted_total: Mapped[Decimal | None] = mapped_column(_MONEY)
    expected_total: Mapped[Decimal | None] = mapped_column(_MONEY)
    difference: Mapped[Decimal | None] = mapped_column(_MONEY)
    status: Mapped[str] = mapped_column(String(8), default="OPEN", nullable=False)
    notes_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="cash_sessions.notes")
    )
