# SPDX-License-Identifier: AGPL-3.0-or-later
"""Modelli di farmacia e magazzino (migrazione 0011)."""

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
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from opencare.core.ids import new_ulid
from opencare.core.timeutil import utcnow
from opencare.db.base import Base, TimestampMixin
from opencare.db.types import EncryptedString
from opencare.domain import enums


class Supplier(Base, TimestampMixin):
    __tablename__ = "suppliers"

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    name: Mapped[str] = mapped_column(String(160), unique=True, nullable=False)
    vat_number: Mapped[str | None] = mapped_column(String(32))
    email_enc: Mapped[str | None] = mapped_column(EncryptedString(aad="suppliers.email"))
    phone_enc: Mapped[str | None] = mapped_column(EncryptedString(aad="suppliers.phone"))
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class PharmacyItem(Base, TimestampMixin):
    __tablename__ = "pharmacy_items"
    __table_args__ = (
        UniqueConstraint("code", name="uq_pharmacy_items_code"),
        CheckConstraint(enums.sql_in("kind", enums.PHARMACY_ITEM_KINDS), name="kind"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    kind: Mapped[str] = mapped_column(String(12), default="DRUG", nullable=False)
    unit: Mapped[str] = mapped_column(String(24), default="PZ", nullable=False)
    atc_code: Mapped[str | None] = mapped_column(String(16))
    controlled_drug: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class PharmacyLot(Base, TimestampMixin):
    __tablename__ = "pharmacy_lots"
    __table_args__ = (
        UniqueConstraint("item_id", "lot_number", name="uq_pharmacy_lots_number"),
        CheckConstraint(
            enums.sql_in("status", enums.PHARMACY_LOT_STATUSES), name="status"
        ),
        CheckConstraint("quantity_received >= 0", name="quantity_positive"),
        Index("ix_pharmacy_lots_expiry", "expiry_date", "status"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    item_id: Mapped[str] = mapped_column(
        ForeignKey("pharmacy_items.id", ondelete="RESTRICT"), nullable=False
    )
    lot_number: Mapped[str] = mapped_column(String(48), nullable=False)
    expiry_date: Mapped[date] = mapped_column(Date, nullable=False)
    quantity_received: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_cost: Mapped[Decimal | None] = mapped_column(Numeric(12, 4))
    supplier_id: Mapped[str | None] = mapped_column(
        ForeignKey("suppliers.id", ondelete="RESTRICT")
    )
    status: Mapped[str] = mapped_column(String(16), default="ACTIVE", nullable=False)


class StockMovement(Base):
    """Movimento append-only: la giacenza è sempre una somma (trigger)."""

    __tablename__ = "stock_movements"
    __table_args__ = (
        CheckConstraint(
            enums.sql_in("movement_type", enums.STOCK_MOVEMENT_TYPES), name="movement_type"
        ),
        CheckConstraint("quantity <> 0", name="quantity_nonzero"),
        Index("ix_stock_movements_item", "item_id", "occurred_at"),
        Index("ix_stock_movements_department", "to_department_id", "occurred_at"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    item_id: Mapped[str] = mapped_column(
        ForeignKey("pharmacy_items.id", ondelete="RESTRICT"), nullable=False
    )
    lot_id: Mapped[str | None] = mapped_column(
        ForeignKey("pharmacy_lots.id", ondelete="RESTRICT")
    )
    movement_type: Mapped[str] = mapped_column(String(24), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    to_department_id: Mapped[str | None] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT")
    )
    to_patient_id: Mapped[str | None] = mapped_column(
        ForeignKey("patients.id", ondelete="RESTRICT")
    )
    er_access_id: Mapped[str | None] = mapped_column(
        ForeignKey("er_accesses.id", ondelete="SET NULL")
    )
    reason: Mapped[str | None] = mapped_column(Text)
    occurred_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    actor_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    reference_document: Mapped[str | None] = mapped_column(String(80))


class StockThreshold(Base, TimestampMixin):
    __tablename__ = "stock_thresholds"
    __table_args__ = (
        UniqueConstraint("item_id", "department_id", name="uq_stock_thresholds_item_dept"),
        CheckConstraint("min_quantity >= 0", name="min_positive"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    item_id: Mapped[str] = mapped_column(
        ForeignKey("pharmacy_items.id", ondelete="CASCADE"), nullable=False
    )
    department_id: Mapped[str | None] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT")
    )
    min_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    reorder_quantity: Mapped[int | None] = mapped_column(Integer)


class EmergencyKit(Base, TimestampMixin):
    __tablename__ = "emergency_kits"
    __table_args__ = (UniqueConstraint("code", name="uq_emergency_kits_code"),)

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    department_id: Mapped[str | None] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT")
    )
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime)


class EmergencyKitItem(Base, TimestampMixin):
    __tablename__ = "emergency_kit_items"
    __table_args__ = (
        UniqueConstraint("kit_id", "item_id", name="uq_emergency_kit_items_pair"),
        CheckConstraint("required_quantity >= 1", name="required_positive"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    kit_id: Mapped[str] = mapped_column(
        ForeignKey("emergency_kits.id", ondelete="CASCADE"), nullable=False
    )
    item_id: Mapped[str] = mapped_column(
        ForeignKey("pharmacy_items.id", ondelete="RESTRICT"), nullable=False
    )
    required_quantity: Mapped[int] = mapped_column(Integer, nullable=False)


class KitCheck(Base):
    __tablename__ = "kit_checks"
    __table_args__ = (Index("ix_kit_checks_kit", "kit_id", "checked_at"),)

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    kit_id: Mapped[str] = mapped_column(
        ForeignKey("emergency_kits.id", ondelete="CASCADE"), nullable=False
    )
    checked_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    checked_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    complete: Mapped[bool] = mapped_column(Boolean, nullable=False)
    discrepancies_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="kit_checks.discrepancies")
    )
    signature_capture_id: Mapped[str | None] = mapped_column(
        ForeignKey("signature_captures.id", ondelete="SET NULL")
    )
