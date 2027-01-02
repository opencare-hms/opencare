# SPDX-License-Identifier: AGPL-3.0-or-later
"""Modelli delle prestazioni sanitarie (migrazione 0020).

* ``HealthcareProcedure`` — nomenclatore delle prestazioni (codice, nome,
  categoria, tariffa indicativa).
* ``AdmissionProcedure`` — prestazione erogata durante un ricovero.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from opencare.core.ids import new_ulid
from opencare.db.base import Base, TimestampMixin
from opencare.db.types import EncryptedString
from opencare.domain import enums


class HealthcareProcedure(Base, TimestampMixin):
    __tablename__ = "healthcare_procedures"
    __table_args__ = (
        UniqueConstraint("code", name="uq_healthcare_procedures_code"),
        CheckConstraint(
            enums.sql_in("category", enums.PROCEDURE_CATEGORIES), name="category"
        ),
        Index("ix_healthcare_procedures_category", "category", "active"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(16), nullable=False)
    tariff: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class AdmissionProcedure(Base, TimestampMixin):
    __tablename__ = "admission_procedures"
    __table_args__ = (
        CheckConstraint("quantity >= 1", name="quantity_positive"),
        Index("ix_admission_procedures_admission", "admission_id", "performed_on"),
        Index("ix_admission_procedures_procedure", "procedure_id"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    admission_id: Mapped[str] = mapped_column(
        ForeignKey("admissions.id", ondelete="CASCADE"), nullable=False
    )
    procedure_id: Mapped[str] = mapped_column(
        ForeignKey("healthcare_procedures.id", ondelete="RESTRICT"), nullable=False
    )
    performed_on: Mapped[date] = mapped_column(Date, nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    notes_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="admission_procedures.notes")
    )
    recorded_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )


__all__ = ["AdmissionProcedure", "HealthcareProcedure"]
