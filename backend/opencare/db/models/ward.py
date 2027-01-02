# SPDX-License-Identifier: AGPL-3.0-or-later
"""Modelli della degenza: consulenze, terapia, bilancio idrico, score, social.

Migrazione 0021_ward.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from opencare.core.ids import new_ulid
from opencare.core.timeutil import utcnow
from opencare.db.base import Base, TimestampMixin
from opencare.db.types import EncryptedString
from opencare.domain import enums


class AdmissionConsultation(Base, TimestampMixin):
    __tablename__ = "admission_consultations"
    __table_args__ = (
        CheckConstraint(enums.sql_in("status", enums.CONSULTATION_STATUSES), name="status"),
        Index("ix_admission_consultations_admission", "admission_id", "requested_at"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    admission_id: Mapped[str] = mapped_column(
        ForeignKey("admissions.id", ondelete="CASCADE"), nullable=False
    )
    specialty: Mapped[str] = mapped_column(String(80), nullable=False)
    reason_enc: Mapped[str] = mapped_column(
        EncryptedString(aad="admission_consultations.reason"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(12), default="REQUESTED", nullable=False)
    request_notes_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="admission_consultations.request_notes")
    )
    response_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="admission_consultations.response")
    )
    requested_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    requested_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    responded_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    responded_at: Mapped[datetime | None] = mapped_column(DateTime)


class TherapyPrescription(Base, TimestampMixin):
    """Scheda Unica di Terapia: farmaco, dose, via e orari di somministrazione."""

    __tablename__ = "therapy_prescriptions"
    __table_args__ = (
        CheckConstraint("schedule_times <> ''", name="schedule_times_required"),
        Index("ix_therapy_prescriptions_admission", "admission_id", "active"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    admission_id: Mapped[str] = mapped_column(
        ForeignKey("admissions.id", ondelete="CASCADE"), nullable=False
    )
    drug_name_enc: Mapped[str] = mapped_column(
        EncryptedString(aad="therapy_prescriptions.drug_name"), nullable=False
    )
    dose: Mapped[str] = mapped_column(String(80), nullable=False)
    route: Mapped[str] = mapped_column(String(40), nullable=False)
    frequency: Mapped[str | None] = mapped_column(String(80))
    schedule_times: Mapped[str] = mapped_column(Text, nullable=False)
    start_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    end_at: Mapped[datetime | None] = mapped_column(DateTime)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notes_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="therapy_prescriptions.notes")
    )
    prescribed_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )


class TherapyAdministration(Base):
    __tablename__ = "therapy_administrations"
    __table_args__ = (
        CheckConstraint(
            enums.sql_in("status", enums.THERAPY_ADMIN_STATUSES), name="status"
        ),
        Index(
            "ix_therapy_administrations_prescription",
            "prescription_id",
            "scheduled_for",
        ),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    prescription_id: Mapped[str] = mapped_column(
        ForeignKey("therapy_prescriptions.id", ondelete="CASCADE"), nullable=False
    )
    admission_id: Mapped[str] = mapped_column(
        ForeignKey("admissions.id", ondelete="CASCADE"), nullable=False
    )
    scheduled_for: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    status: Mapped[str] = mapped_column(String(12), default="GIVEN", nullable=False)
    administered_at: Mapped[datetime | None] = mapped_column(DateTime)
    administered_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    notes_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="therapy_administrations.notes")
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


class FluidBalance(Base):
    """Entrate e uscite di liquido, per il bilancio idrico giornaliero."""

    __tablename__ = "fluid_balances"
    __table_args__ = (
        Index("ix_fluid_balances_admission", "admission_id", "recorded_at"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    admission_id: Mapped[str] = mapped_column(
        ForeignKey("admissions.id", ondelete="CASCADE"), nullable=False
    )
    recorded_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    intake_oral_ml: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    intake_iv_ml: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    intake_other_ml: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    output_urine_ml: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    output_drain_ml: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    output_other_ml: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    notes_enc: Mapped[str | None] = mapped_column(EncryptedString(aad="fluid_balances.notes"))
    recorded_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


class ClinicalScore(Base):
    """Score calcolati automaticamente (SOFA, NEWS2) con andamento."""

    __tablename__ = "clinical_scores"
    __table_args__ = (
        CheckConstraint(enums.sql_in("kind", enums.SCORE_KINDS), name="kind"),
        Index("ix_clinical_scores_admission", "admission_id", "recorded_at"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    admission_id: Mapped[str] = mapped_column(
        ForeignKey("admissions.id", ondelete="CASCADE"), nullable=False
    )
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    inputs_enc: Mapped[str] = mapped_column(
        EncryptedString(aad="clinical_scores.inputs"), nullable=False
    )
    total: Mapped[int] = mapped_column(Integer, nullable=False)
    components_enc: Mapped[str] = mapped_column(
        EncryptedString(aad="clinical_scores.components"), nullable=False
    )
    recorded_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    recorded_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


class UserDashboardPreference(Base):
    __tablename__ = "user_dashboard_preferences"

    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    widgets_json: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow, onupdate=utcnow
    )


class ChatMessage(Base):
    __tablename__ = "chat_messages"
    __table_args__ = (Index("ix_chat_messages_created", "created_at"),)

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    department_id: Mapped[str | None] = mapped_column(
        ForeignKey("departments.id", ondelete="SET NULL")
    )
    author_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    body_enc: Mapped[str] = mapped_column(
        EncryptedString(aad="chat_messages.body"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


class BulletinPost(Base, TimestampMixin):
    __tablename__ = "bulletin_posts"

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    author_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    title_enc: Mapped[str] = mapped_column(
        EncryptedString(aad="bulletin_posts.title"), nullable=False
    )
    body_enc: Mapped[str] = mapped_column(
        EncryptedString(aad="bulletin_posts.body"), nullable=False
    )
    pinned: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class SurgeryObservation(Base):
    __tablename__ = "surgery_observations"
    __table_args__ = (
        Index("ix_surgery_observations_procedure", "procedure_id", "measured_at"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    procedure_id: Mapped[str] = mapped_column(
        ForeignKey("surgical_procedures.id", ondelete="CASCADE"), nullable=False
    )
    values_json_enc: Mapped[str] = mapped_column(
        EncryptedString(aad="surgery_observations.values"), nullable=False
    )
    measured_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    recorded_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    news2_score: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


class SurgeryMedication(Base):
    __tablename__ = "surgery_medications"
    __table_args__ = (
        Index("ix_surgery_medications_procedure", "procedure_id", "administered_at"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    procedure_id: Mapped[str] = mapped_column(
        ForeignKey("surgical_procedures.id", ondelete="CASCADE"), nullable=False
    )
    drug_name_enc: Mapped[str] = mapped_column(
        EncryptedString(aad="surgery_medications.drug_name"), nullable=False
    )
    dose: Mapped[str] = mapped_column(String(80), nullable=False)
    route: Mapped[str] = mapped_column(String(40), nullable=False)
    administered_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    recorded_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


class SurgeryFluid(Base):
    __tablename__ = "surgery_fluids"
    __table_args__ = (Index("ix_surgery_fluids_procedure", "procedure_id", "recorded_at"),)

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    procedure_id: Mapped[str] = mapped_column(
        ForeignKey("surgical_procedures.id", ondelete="CASCADE"), nullable=False
    )
    recorded_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    intake_ml: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    output_ml: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    notes_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="surgery_fluids.notes")
    )
    recorded_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


class SurgeryMaterial(Base):
    __tablename__ = "surgery_materials"
    __table_args__ = (
        Index("ix_surgery_materials_procedure", "procedure_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    procedure_id: Mapped[str] = mapped_column(
        ForeignKey("surgical_procedures.id", ondelete="CASCADE"), nullable=False
    )
    item_id: Mapped[str] = mapped_column(
        ForeignKey("pharmacy_items.id", ondelete="RESTRICT"), nullable=False
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    movement_id: Mapped[str | None] = mapped_column(
        ForeignKey("stock_movements.id", ondelete="SET NULL")
    )
    notes_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="surgery_materials.notes")
    )
    recorded_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


class SurgeryItemCount(Base):
    """Conteggio ferri, garze e aghi: iniziale e finale a verifica."""

    __tablename__ = "surgery_item_counts"
    __table_args__ = (
        CheckConstraint(
            enums.sql_in("kind", enums.SURGERY_COUNT_KINDS), name="kind"
        ),
        CheckConstraint("initial_count >= 0 AND final_count >= 0", name="counts_positive"),
        Index("ix_surgery_item_counts_procedure", "procedure_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    procedure_id: Mapped[str] = mapped_column(
        ForeignKey("surgical_procedures.id", ondelete="CASCADE"), nullable=False
    )
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    item_name_enc: Mapped[str] = mapped_column(
        EncryptedString(aad="surgery_item_counts.item_name"), nullable=False
    )
    initial_count: Mapped[int] = mapped_column(Integer, nullable=False)
    final_count: Mapped[int] = mapped_column(Integer, nullable=False)
    correct: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notes_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="surgery_item_counts.notes")
    )
    recorded_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


__all__ = [
    "AdmissionConsultation",
    "BulletinPost",
    "ChatMessage",
    "ClinicalScore",
    "FluidBalance",
    "SurgeryFluid",
    "SurgeryItemCount",
    "SurgeryMaterial",
    "SurgeryMedication",
    "SurgeryObservation",
    "TherapyAdministration",
    "TherapyPrescription",
    "UserDashboardPreference",
]
