# SPDX-License-Identifier: AGPL-3.0-or-later
"""Modelli del blocco operatorio (migrazione 0019).

Sedute operatorie, lista operatoria, check-list di sicurezza in tre fasi,
cartella anestesiologica e registro operatorio.
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column

from opencare.core.ids import new_ulid
from opencare.db.base import Base, TimestampMixin
from opencare.db.types import EncryptedString
from opencare.domain import enums


class OperatingSession(Base, TimestampMixin):
    __tablename__ = "operating_sessions"
    __table_args__ = (
        CheckConstraint(
            enums.sql_in("status", enums.SURGERY_SESSION_STATUSES), name="status"
        ),
        Index("ix_operating_sessions_day", "session_date", "room_id"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    room_id: Mapped[str | None] = mapped_column(
        ForeignKey("rooms.id", ondelete="SET NULL")
    )
    session_date: Mapped[date] = mapped_column(Date, nullable=False)
    start_at: Mapped[datetime | None] = mapped_column(DateTime)
    end_at: Mapped[datetime | None] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(String(12), default="PLANNED", nullable=False)
    notes_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="operating_sessions.notes")
    )
    created_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )


class SurgicalProcedure(Base, TimestampMixin):
    __tablename__ = "surgical_procedures"
    __table_args__ = (
        CheckConstraint(
            enums.sql_in("status", enums.SURGERY_PROCEDURE_STATUSES), name="status"
        ),
        CheckConstraint(enums.sql_in("urgency", enums.SURGERY_URGENCIES), name="urgency"),
        CheckConstraint(
            enums.sql_in("anesthesia_type", enums.SURGERY_ANESTHESIA_TYPES),
            name="anesthesia_type",
        ),
        CheckConstraint("asa_class IS NULL OR asa_class BETWEEN 1 AND 5", name="asa_range"),
        CheckConstraint(
            "specimens_count IS NULL OR specimens_count >= 0", name="specimens_positive"
        ),
        CheckConstraint("blood_loss_ml IS NULL OR blood_loss_ml >= 0", name="blood_loss_positive"),
        Index("ix_surgical_procedures_session", "session_id", "scheduled_at"),
        Index("ix_surgical_procedures_patient", "patient_id", "scheduled_at"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    session_id: Mapped[str] = mapped_column(
        ForeignKey("operating_sessions.id", ondelete="CASCADE"), nullable=False
    )
    patient_id: Mapped[str] = mapped_column(
        ForeignKey("patients.id", ondelete="RESTRICT"), nullable=False
    )
    admission_id: Mapped[str | None] = mapped_column(
        ForeignKey("admissions.id", ondelete="SET NULL")
    )
    procedure_code: Mapped[str | None] = mapped_column(String(16))
    procedure_name_enc: Mapped[str] = mapped_column(
        EncryptedString(aad="surgical_procedures.procedure_name"), nullable=False
    )
    urgency: Mapped[str] = mapped_column(String(12), default="ELECTIVE", nullable=False)
    status: Mapped[str] = mapped_column(String(12), default="PLANNED", nullable=False)
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime)
    started_at: Mapped[datetime | None] = mapped_column(DateTime)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime)
    surgeon_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    anesthetist_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    anesthesia_type: Mapped[str] = mapped_column(String(12), default="NONE", nullable=False)
    asa_class: Mapped[int | None] = mapped_column(Integer)
    sign_in_at: Mapped[datetime | None] = mapped_column(DateTime)
    time_out_at: Mapped[datetime | None] = mapped_column(DateTime)
    sign_out_at: Mapped[datetime | None] = mapped_column(DateTime)
    anesthesia_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="surgical_procedures.anesthesia")
    )
    report_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="surgical_procedures.report")
    )
    # Cartella anestesiologica strutturata.
    premedication_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="surgical_procedures.premedication")
    )
    induction_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="surgical_procedures.induction")
    )
    maintenance_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="surgical_procedures.maintenance")
    )
    emergence_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="surgical_procedures.emergence")
    )
    airway_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="surgical_procedures.airway")
    )
    monitoring_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="surgical_procedures.monitoring")
    )
    # Registro operatorio strutturato.
    findings_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="surgical_procedures.findings")
    )
    closure_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="surgical_procedures.closure")
    )
    team_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="surgical_procedures.team")
    )
    specimens_count: Mapped[int | None] = mapped_column(Integer)
    blood_loss_ml: Mapped[int | None] = mapped_column(Integer)
    cancel_reason_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="surgical_procedures.cancel_reason")
    )
    created_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )


__all__ = ["OperatingSession", "SurgicalProcedure"]
