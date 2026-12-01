# SPDX-License-Identifier: AGPL-3.0-or-later
"""Modelli dell'ambulatorio e dell'agenda (migrazione 0008)."""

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
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from opencare.core.ids import new_ulid
from opencare.core.timeutil import utcnow
from opencare.db.base import Base, TimestampMixin
from opencare.db.types import EncryptedString
from opencare.domain import enums


class Clinic(Base, TimestampMixin):
    __tablename__ = "clinics"
    __table_args__ = (
        UniqueConstraint("code", name="uq_clinics_code"),
        CheckConstraint("slot_minutes >= 5", name="slot_minutes_positive"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    department_id: Mapped[str | None] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT")
    )
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name_key: Mapped[str] = mapped_column(String(160), nullable=False)
    specialty: Mapped[str | None] = mapped_column(String(80))
    slot_minutes: Mapped[int] = mapped_column(Integer, default=20, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class AppointmentSlot(Base, TimestampMixin):
    __tablename__ = "appointment_slots"
    __table_args__ = (
        CheckConstraint(enums.sql_in("status", enums.SLOT_STATUSES), name="status"),
        CheckConstraint("ends_at > starts_at", name="slot_order"),
        UniqueConstraint(
            "clinic_id", "clinician_id", "starts_at", name="uq_appointment_slots_time"
        ),
        Index("ix_appointment_slots_agenda", "clinic_id", "starts_at"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    clinic_id: Mapped[str] = mapped_column(
        ForeignKey("clinics.id", ondelete="RESTRICT"), nullable=False
    )
    clinician_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    starts_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    ends_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    status: Mapped[str] = mapped_column(String(12), default="FREE", nullable=False)


class Appointment(Base, TimestampMixin):
    __tablename__ = "appointments"
    __table_args__ = (
        UniqueConstraint("slot_id", name="uq_appointments_slot"),
        CheckConstraint(enums.sql_in("status", enums.APPOINTMENT_STATUSES), name="status"),
        Index("ix_appointments_patient", "patient_id", "created_at"),
        Index("ix_appointments_clinic", "clinic_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    slot_id: Mapped[str] = mapped_column(
        ForeignKey("appointment_slots.id", ondelete="RESTRICT"), nullable=False
    )
    patient_id: Mapped[str] = mapped_column(
        ForeignKey("patients.id", ondelete="RESTRICT"), nullable=False
    )
    clinic_id: Mapped[str] = mapped_column(
        ForeignKey("clinics.id", ondelete="RESTRICT"), nullable=False
    )
    clinician_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    reason_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="appointments.reason")
    )
    status: Mapped[str] = mapped_column(String(16), default="SCHEDULED", nullable=False)
    booker_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    from_er: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    encounter_id: Mapped[str | None] = mapped_column(String(26))
    follow_up_of_visit_id: Mapped[str | None] = mapped_column(String(26))
    cancellation_reason_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="appointments.cancellation_reason")
    )


class OpdVisit(Base, TimestampMixin):
    __tablename__ = "opd_visits"
    __table_args__ = (
        UniqueConstraint("encounter_id", name="uq_opd_visits_encounter"),
        UniqueConstraint("appointment_id", name="uq_opd_visits_appointment"),
        Index("ix_opd_visits_patient", "clinic_id", "started_at"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    encounter_id: Mapped[str] = mapped_column(
        ForeignKey("encounters.id", ondelete="RESTRICT"), nullable=False
    )
    appointment_id: Mapped[str | None] = mapped_column(
        ForeignKey("appointments.id", ondelete="RESTRICT")
    )
    clinic_id: Mapped[str] = mapped_column(
        ForeignKey("clinics.id", ondelete="RESTRICT"), nullable=False
    )
    anamnesis_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="opd_visits.anamnesis")
    )
    objective_exam_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="opd_visits.objective_exam")
    )
    diagnosis_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="opd_visits.diagnosis")
    )
    therapy_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="opd_visits.therapy")
    )
    follow_up_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="opd_visits.follow_up")
    )
    started_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime)
    clinician_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )


class QueueTicket(Base, TimestampMixin):
    __tablename__ = "queue_tickets"
    __table_args__ = (
        CheckConstraint(enums.sql_in("status", enums.QUEUE_STATUSES), name="status"),
        CheckConstraint("number >= 1", name="number_positive"),
        Index("ix_queue_tickets_clinic", "clinic_id", "issued_at"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    clinic_id: Mapped[str] = mapped_column(
        ForeignKey("clinics.id", ondelete="RESTRICT"), nullable=False
    )
    patient_id: Mapped[str] = mapped_column(
        ForeignKey("patients.id", ondelete="RESTRICT"), nullable=False
    )
    appointment_id: Mapped[str | None] = mapped_column(
        ForeignKey("appointments.id", ondelete="RESTRICT")
    )
    number: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="WAITING", nullable=False)
    issued_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    called_at: Mapped[datetime | None] = mapped_column(DateTime)


class Prescription(Base, TimestampMixin):
    __tablename__ = "prescriptions"
    __table_args__ = (
        CheckConstraint(enums.sql_in("kind", enums.PRESCRIPTION_KINDS), name="kind"),
        CheckConstraint(enums.sql_in("status", enums.PRESCRIPTION_STATUSES), name="status"),
        Index("ix_prescriptions_visit", "opd_visit_id", "issued_at"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    opd_visit_id: Mapped[str] = mapped_column(
        ForeignKey("opd_visits.id", ondelete="CASCADE"), nullable=False
    )
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    payload_json_enc: Mapped[str] = mapped_column(
        EncryptedString(aad="prescriptions.payload"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(12), default="ISSUED", nullable=False)
    issued_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    issued_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    document_id: Mapped[str | None] = mapped_column(
        ForeignKey("clinical_documents.id", ondelete="SET NULL")
    )

    @property
    def payload(self) -> dict:
        import json

        return json.loads(self.payload_json_enc)
