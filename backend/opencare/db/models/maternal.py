# SPDX-License-Identifier: AGPL-3.0-or-later
"""Modelli materno-infantili e anagrafe vaccinale (migrazione 0011)."""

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


class Pregnancy(Base, TimestampMixin):
    __tablename__ = "pregnancies"
    __table_args__ = (
        CheckConstraint(enums.sql_in("status", enums.PREGNANCY_STATUSES), name="status"),
        CheckConstraint(
            enums.sql_in("risk_level", enums.PREGNANCY_RISK_LEVELS), name="risk_level"
        ),
        Index("ix_pregnancies_patient", "patient_id", "started_at"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    patient_id: Mapped[str] = mapped_column(
        ForeignKey("patients.id", ondelete="RESTRICT"), nullable=False
    )
    lmp: Mapped[date | None] = mapped_column(Date)
    edd: Mapped[date | None] = mapped_column(Date)
    gravida: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    para: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    risk_level: Mapped[str] = mapped_column(String(8), default="LOW", nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="ACTIVE", nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime)
    notes_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="pregnancies.notes")
    )


class PrenatalVisit(Base):
    __tablename__ = "prenatal_visits"
    __table_args__ = (
        CheckConstraint("pa_systolic BETWEEN 40 AND 300", name="pa_systolic_range"),
        CheckConstraint("pa_diastolic BETWEEN 20 AND 200", name="pa_diastolic_range"),
        Index("ix_prenatal_visits_pregnancy", "pregnancy_id", "visited_at"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    pregnancy_id: Mapped[str] = mapped_column(
        ForeignKey("pregnancies.id", ondelete="CASCADE"), nullable=False
    )
    visited_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    weight_kg: Mapped[Decimal | None] = mapped_column(Numeric(5, 1))
    pa_systolic: Mapped[int | None] = mapped_column(Integer)
    pa_diastolic: Mapped[int | None] = mapped_column(Integer)
    gestational_week: Mapped[int | None] = mapped_column(Integer)
    findings_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="prenatal_visits.findings")
    )
    clinician_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    encounter_id: Mapped[str | None] = mapped_column(
        ForeignKey("encounters.id", ondelete="SET NULL")
    )


class Delivery(Base, TimestampMixin):
    __tablename__ = "deliveries"
    __table_args__ = (
        CheckConstraint(enums.sql_in("mode", enums.DELIVERY_MODES), name="mode"),
        UniqueConstraint("pregnancy_id", name="uq_deliveries_pregnancy"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    pregnancy_id: Mapped[str] = mapped_column(
        ForeignKey("pregnancies.id", ondelete="RESTRICT"), nullable=False
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime)
    delivered_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    mode: Mapped[str] = mapped_column(String(12), nullable=False)
    gestational_week: Mapped[int | None] = mapped_column(Integer)
    complications_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="deliveries.complications")
    )
    midwife_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    clinician_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    admission_id: Mapped[str | None] = mapped_column(
        ForeignKey("admissions.id", ondelete="SET NULL")
    )


class Newborn(Base):
    __tablename__ = "newborns"
    __table_args__ = (
        CheckConstraint(enums.sql_in("outcome", enums.NEWBORN_OUTCOMES), name="outcome"),
        Index("ix_newborns_delivery", "delivery_id"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    delivery_id: Mapped[str] = mapped_column(
        ForeignKey("deliveries.id", ondelete="CASCADE"), nullable=False
    )
    patient_id: Mapped[str] = mapped_column(
        ForeignKey("patients.id", ondelete="RESTRICT"), nullable=False
    )
    apgar_1: Mapped[int | None] = mapped_column(Integer)
    apgar_5: Mapped[int | None] = mapped_column(Integer)
    weight_g: Mapped[int | None] = mapped_column(Integer)
    length_cm: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))
    sex: Mapped[str] = mapped_column(String(1), default="U", nullable=False)
    outcome: Mapped[str] = mapped_column(String(12), default="ALIVE", nullable=False)


class Vaccine(Base, TimestampMixin):
    __tablename__ = "vaccines"
    __table_args__ = (UniqueConstraint("code", name="uq_vaccines_code"),)

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    code: Mapped[str] = mapped_column(String(24), nullable=False)
    name_key: Mapped[str] = mapped_column(String(160), nullable=False)
    doses_required: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    interval_days: Mapped[int | None] = mapped_column(Integer)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Vaccination(Base, TimestampMixin):
    __tablename__ = "vaccinations"
    __table_args__ = (
        UniqueConstraint(
            "patient_id", "vaccine_id", "dose_number", name="uq_vaccinations_dose"
        ),
        Index("ix_vaccinations_patient", "patient_id", "administered_on"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    patient_id: Mapped[str] = mapped_column(
        ForeignKey("patients.id", ondelete="RESTRICT"), nullable=False
    )
    vaccine_id: Mapped[str] = mapped_column(
        ForeignKey("vaccines.id", ondelete="RESTRICT"), nullable=False
    )
    dose_number: Mapped[int] = mapped_column(Integer, nullable=False)
    administered_on: Mapped[date] = mapped_column(Date, nullable=False)
    lot_number: Mapped[str | None] = mapped_column(String(48))
    site: Mapped[str | None] = mapped_column(String(48))
    administered_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    encounter_id: Mapped[str | None] = mapped_column(
        ForeignKey("encounters.id", ondelete="SET NULL")
    )
    notes_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="vaccinations.notes")
    )


class VaccinationCertificate(Base):
    __tablename__ = "vaccination_certificates"
    __table_args__ = (
        CheckConstraint(
            enums.sql_in("kind", enums.VACCINATION_CERTIFICATE_KINDS), name="kind"
        ),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    patient_id: Mapped[str] = mapped_column(
        ForeignKey("patients.id", ondelete="RESTRICT"), nullable=False
    )
    document_id: Mapped[str | None] = mapped_column(
        ForeignKey("clinical_documents.id", ondelete="SET NULL")
    )
    kind: Mapped[str] = mapped_column(String(16), default="VACCINATION", nullable=False)
    issued_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    issued_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
