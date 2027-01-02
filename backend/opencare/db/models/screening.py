# SPDX-License-Identifier: AGPL-3.0-or-later
"""Modelli degli screening oncologici (migrazione 0018).

Ispirati ai requisiti dei programmi di screening italiani (invito, sollecito,
esclusioni, adesione, approfondimento di secondo livello, indicatori).
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from opencare.core.ids import new_ulid
from opencare.core.timeutil import utcnow
from opencare.db.base import Base, TimestampMixin
from opencare.db.types import EncryptedString
from opencare.domain import enums


class ScreeningProgram(Base, TimestampMixin):
    __tablename__ = "screening_programs"
    __table_args__ = (
        UniqueConstraint("code", name="uq_screening_programs_code"),
        CheckConstraint(enums.sql_in("kind", enums.SCREENING_KINDS), name="kind"),
        CheckConstraint("age_min IS NULL OR age_min BETWEEN 0 AND 120", name="age_min_range"),
        CheckConstraint("age_max IS NULL OR age_max BETWEEN 1 AND 120", name="age_max_range"),
        CheckConstraint("interval_months BETWEEN 1 AND 120", name="interval_range"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    code: Mapped[str] = mapped_column(String(24), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    target_sex: Mapped[str | None] = mapped_column(String(1))
    age_min: Mapped[int | None] = mapped_column(Integer)
    age_max: Mapped[int | None] = mapped_column(Integer)
    interval_months: Mapped[int] = mapped_column(Integer, default=24, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class ScreeningInvitation(Base, TimestampMixin):
    __tablename__ = "screening_invitations"
    __table_args__ = (
        CheckConstraint(
            enums.sql_in("invitation_type", enums.SCREENING_INVITATION_TYPES),
            name="invitation_type",
        ),
        CheckConstraint(
            enums.sql_in("status", enums.SCREENING_INVITATION_STATUSES), name="status"
        ),
        CheckConstraint(enums.sql_in("outcome", enums.SCREENING_OUTCOMES), name="outcome"),
        CheckConstraint(
            "second_level_outcome IS NULL OR "
            + enums.sql_in("second_level_outcome", enums.SCREENING_SECOND_LEVEL_OUTCOMES),
            name="second_level_outcome",
        ),
        Index("ix_screening_invitations_program", "program_id", "status"),
        Index("ix_screening_invitations_patient", "patient_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    program_id: Mapped[str] = mapped_column(
        ForeignKey("screening_programs.id", ondelete="CASCADE"), nullable=False
    )
    patient_id: Mapped[str] = mapped_column(
        ForeignKey("patients.id", ondelete="RESTRICT"), nullable=False
    )
    invitation_type: Mapped[str] = mapped_column(String(12), default="ROUTINE", nullable=False)
    status: Mapped[str] = mapped_column(String(12), default="PLANNED", nullable=False)
    scheduled_on: Mapped[date] = mapped_column(Date, nullable=False)
    sent_on: Mapped[date | None] = mapped_column(Date)
    last_reminder_on: Mapped[date | None] = mapped_column(Date)
    remind_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    appointment_at: Mapped[datetime | None] = mapped_column(DateTime)
    performed_on: Mapped[date | None] = mapped_column(Date)
    outcome: Mapped[str | None] = mapped_column(String(16))
    second_level_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    second_level_on: Mapped[date | None] = mapped_column(Date)
    second_level_outcome: Mapped[str | None] = mapped_column(String(16))
    notes_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="screening_invitations.notes")
    )
    created_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    closed_at: Mapped[datetime | None] = mapped_column(DateTime)


class ScreeningExclusion(Base):
    __tablename__ = "screening_exclusions"
    __table_args__ = (
        CheckConstraint(
            enums.sql_in("kind", enums.SCREENING_EXCLUSION_KINDS), name="kind"
        ),
        CheckConstraint("ends_on IS NULL OR ends_on >= starts_on", name="date_order"),
        Index("ix_screening_exclusions_program", "program_id", "patient_id"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    program_id: Mapped[str] = mapped_column(
        ForeignKey("screening_programs.id", ondelete="CASCADE"), nullable=False
    )
    patient_id: Mapped[str] = mapped_column(
        ForeignKey("patients.id", ondelete="RESTRICT"), nullable=False
    )
    kind: Mapped[str] = mapped_column(String(12), default="TEMPORARY", nullable=False)
    reason_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="screening_exclusions.reason")
    )
    starts_on: Mapped[date] = mapped_column(Date, default=utcnow, nullable=False)
    ends_on: Mapped[date | None] = mapped_column(Date)
    created_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)


__all__ = ["ScreeningProgram", "ScreeningInvitation", "ScreeningExclusion"]
