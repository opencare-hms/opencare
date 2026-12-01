# SPDX-License-Identifier: AGPL-3.0-or-later
"""Modelli del Pronto Soccorso (migrazione 0004_er).

``er_accesses`` è l'estensione 1:1 dell'incontro di tipo ``ER``; stato e codice
colore correnti sono proiezioni aggiornate solo dal service, mentre
``er_state_transitions`` e ``er_triages`` sono la verità storica e append-only.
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
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from opencare.core.ids import new_ulid
from opencare.core.timeutil import utcnow
from opencare.db.base import Base, TimestampMixin
from opencare.db.types import EncryptedString
from opencare.domain import enums


class TriageCode(Base, TimestampMixin):
    """Codici colore configurabili con target e tempo di rivalutazione."""

    __tablename__ = "triage_codes"
    __table_args__ = (
        CheckConstraint("target_minutes >= 0", name="target_positive"),
        CheckConstraint("reassessment_minutes >= 0", name="reassessment_positive"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    code: Mapped[str] = mapped_column(String(16), unique=True, nullable=False)
    label_key: Mapped[str] = mapped_column(String(120), nullable=False)
    color_hex: Mapped[str] = mapped_column(String(9), nullable=False)
    icon: Mapped[str | None] = mapped_column(String(16))
    target_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    reassessment_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    priority: Mapped[int] = mapped_column(Integer, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class TriageRule(Base, TimestampMixin):
    """Regola del motore di suggerimento: condizioni JSON e codice risultante."""

    __tablename__ = "triage_rules"
    __table_args__ = (
        CheckConstraint(
            enums.sql_in("output_code", enums.TRIAGE_COLORS), name="output_code"
        ),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    name: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    priority: Mapped[int] = mapped_column(Integer, nullable=False)
    output_code: Mapped[str] = mapped_column(String(16), nullable=False)
    score: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    explanation_key: Mapped[str] = mapped_column(String(160), nullable=False)
    conditions_json: Mapped[str] = mapped_column(Text, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class FastTrack(Base, TimestampMixin):
    """Percorso rapido (es. oculistica, ortopedia minore)."""

    __tablename__ = "fast_tracks"

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    department_id: Mapped[str | None] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT")
    )
    target_minutes: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class ErAccess(Base, TimestampMixin):
    __tablename__ = "er_accesses"
    __table_args__ = (
        UniqueConstraint("encounter_id", name="uq_er_accesses_encounter"),
        UniqueConstraint("access_number", name="uq_er_accesses_number"),
        CheckConstraint(enums.sql_in("state", enums.ER_STATES), name="state"),
        CheckConstraint(
            enums.sql_in("arrival_mode", enums.ER_ARRIVAL_MODES), name="arrival_mode"
        ),
        CheckConstraint(
            enums.sql_in("source", enums.ER_ACCESS_SOURCES), name="source"
        ),
        Index("ux_er_accesses_idempotency", "idempotency_key", unique=True),
        Index(
            "ix_er_accesses_open", "state", "registered_at",
            sqlite_where=text("closed_at IS NULL"),
        ),
        Index("ix_er_accesses_patient", "patient_id", "registered_at"),
        Index("ix_er_accesses_board", "state", "current_triage_code"),
        CheckConstraint(
            "closed_at IS NULL OR closed_at >= registered_at",
            name="closed_after_registration",
        ),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    encounter_id: Mapped[str] = mapped_column(
        ForeignKey("encounters.id", ondelete="RESTRICT"), nullable=False
    )
    patient_id: Mapped[str] = mapped_column(
        ForeignKey("patients.id", ondelete="RESTRICT"), nullable=False
    )
    access_number: Mapped[str] = mapped_column(String(32), nullable=False)
    arrival_mode: Mapped[str] = mapped_column(String(24), default="WALK_IN", nullable=False)
    arrival_notes_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="er_accesses.arrival_notes")
    )
    chief_complaint_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="er_accesses.chief_complaint")
    )
    referral_source: Mapped[str | None] = mapped_column(String(160))
    state: Mapped[str] = mapped_column(String(24), default="REGISTERED", nullable=False)
    is_anonymous: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    provisional_patient_code: Mapped[str | None] = mapped_column(String(32))
    current_triage_code: Mapped[str | None] = mapped_column(
        ForeignKey("triage_codes.code", ondelete="RESTRICT")
    )
    current_room_id: Mapped[str | None] = mapped_column(
        ForeignKey("rooms.id", ondelete="RESTRICT")
    )
    current_clinician_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    proposed_department_id: Mapped[str | None] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT")
    )
    registered_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    triaged_at: Mapped[datetime | None] = mapped_column(DateTime)
    visit_started_at: Mapped[datetime | None] = mapped_column(DateTime)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime)
    wait_target_minutes: Mapped[int | None] = mapped_column(Integer)
    source: Mapped[str] = mapped_column(String(16), default="ONLINE", nullable=False)
    client_created_at: Mapped[datetime | None] = mapped_column(DateTime)
    synced_at: Mapped[datetime | None] = mapped_column(DateTime)
    state_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    idempotency_key: Mapped[str | None] = mapped_column(String(80))
    created_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )


class ErTriage(Base):
    """Valutazione di triage/ritriage immutabile (sequence crescente)."""

    __tablename__ = "er_triages"
    __table_args__ = (
        UniqueConstraint("er_access_id", "sequence", name="uq_er_triages_sequence"),
        CheckConstraint(enums.sql_in("code_assigned", enums.TRIAGE_COLORS), name="assigned"),
        CheckConstraint(
            "code_suggested IS NULL OR "
            + enums.sql_in("code_suggested", enums.TRIAGE_COLORS),
            name="suggested",
        ),
        CheckConstraint(
            "code_assigned = code_suggested OR "
            "override_reason IS NULL OR length(override_reason) >= 10",
            name="override_reason_length",
        ),
        CheckConstraint("sequence >= 1", name="sequence_positive"),
        Index("ix_er_triages_access", "er_access_id", "assessed_at"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    er_access_id: Mapped[str] = mapped_column(
        ForeignKey("er_accesses.id", ondelete="CASCADE"), nullable=False
    )
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    code_assigned: Mapped[str] = mapped_column(String(16), nullable=False)
    code_suggested: Mapped[str | None] = mapped_column(String(16))
    override_reason: Mapped[str | None] = mapped_column(Text)
    chief_complaint_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="er_triages.chief_complaint")
    )
    pa_systolic: Mapped[int | None] = mapped_column(Integer)
    pa_diastolic: Mapped[int | None] = mapped_column(Integer)
    heart_rate: Mapped[int | None] = mapped_column(Integer)
    respiratory_rate: Mapped[int | None] = mapped_column(Integer)
    spo2: Mapped[int | None] = mapped_column(Integer)
    temperature: Mapped[float | None] = mapped_column(Numeric(4, 1))
    glucose: Mapped[int | None] = mapped_column(Integer)
    pain_nrs: Mapped[int | None] = mapped_column(Integer)
    gcs_total: Mapped[int | None] = mapped_column(Integer)
    news2: Mapped[int | None] = mapped_column(Integer)
    pathways: Mapped[str | None] = mapped_column(String(160))
    pregnant: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    trauma: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    allergies_snapshot_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="er_triages.allergies")
    )
    nurse_notes_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="er_triages.notes")
    )
    assessed_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    nurse_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    fast_track_id: Mapped[str | None] = mapped_column(
        ForeignKey("fast_tracks.id", ondelete="RESTRICT")
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


class ErStateTransition(Base):
    """Storia degli stati dell'accesso; ``from_state`` nullo alla creazione."""

    __tablename__ = "er_state_transitions"
    __table_args__ = (
        CheckConstraint(
            "from_state IS NULL OR " + enums.sql_in("from_state", enums.ER_STATES),
            name="from_state",
        ),
        CheckConstraint(enums.sql_in("to_state", enums.ER_STATES), name="to_state"),
        CheckConstraint("duration_seconds IS NULL OR duration_seconds >= 0", name="duration"),
        Index("ix_er_transitions_access", "er_access_id", "occurred_at"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    er_access_id: Mapped[str] = mapped_column(
        ForeignKey("er_accesses.id", ondelete="CASCADE"), nullable=False
    )
    from_state: Mapped[str | None] = mapped_column(String(24))
    to_state: Mapped[str] = mapped_column(String(24), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text)
    actor_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    actor_role: Mapped[str | None] = mapped_column(String(64))
    occurred_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    duration_seconds: Mapped[int | None] = mapped_column(Integer)
    forced: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


class ErAssignment(Base):
    __tablename__ = "er_assignments"
    __table_args__ = (
        Index(
            "ux_er_assignments_active",
            "er_access_id",
            unique=True,
            sqlite_where=text("to_at IS NULL"),
        ),
        Index("ix_er_assignments_room", "room_id", "from_at"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    er_access_id: Mapped[str] = mapped_column(
        ForeignKey("er_accesses.id", ondelete="CASCADE"), nullable=False
    )
    room_id: Mapped[str] = mapped_column(
        ForeignKey("rooms.id", ondelete="RESTRICT"), nullable=False
    )
    clinician_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    from_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    to_at: Mapped[datetime | None] = mapped_column(DateTime)
    assigned_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


class ErNote(Base):
    """Diario PS append-only con rettifica collegata."""

    __tablename__ = "er_notes"
    __table_args__ = (
        CheckConstraint(enums.sql_in("note_type", enums.ER_NOTE_TYPES), name="note_type"),
        Index("ix_er_notes_access", "er_access_id", "recorded_at"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    er_access_id: Mapped[str] = mapped_column(
        ForeignKey("er_accesses.id", ondelete="CASCADE"), nullable=False
    )
    note_type: Mapped[str] = mapped_column(String(24), default="MEDICAL", nullable=False)
    body_enc: Mapped[str] = mapped_column(
        EncryptedString(aad="er_notes.body"), nullable=False
    )
    corrects_note_id: Mapped[str | None] = mapped_column(
        ForeignKey("er_notes.id", ondelete="RESTRICT")
    )
    recorded_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    author_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    author_role: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


class ErConsultation(Base, TimestampMixin):
    __tablename__ = "er_consultations"
    __table_args__ = (
        CheckConstraint(
            enums.sql_in("status", enums.ER_CONSULTATION_STATUSES), name="status"
        ),
        Index("ix_er_consultations_access", "er_access_id", "requested_at"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    er_access_id: Mapped[str] = mapped_column(
        ForeignKey("er_accesses.id", ondelete="CASCADE"), nullable=False
    )
    specialty: Mapped[str] = mapped_column(String(80), nullable=False)
    requested_by: Mapped[str | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    requested_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    consultant_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    answered_at: Mapped[datetime | None] = mapped_column(DateTime)
    outcome_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="er_consultations.outcome")
    )
    status: Mapped[str] = mapped_column(String(16), default="REQUESTED", nullable=False)


class ErProcedure(Base):
    __tablename__ = "er_procedures"
    __table_args__ = (Index("ix_er_procedures_access", "er_access_id", "performed_at"),)

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    er_access_id: Mapped[str] = mapped_column(
        ForeignKey("er_accesses.id", ondelete="CASCADE"), nullable=False
    )
    code: Mapped[str] = mapped_column(String(16), nullable=False)
    description_enc: Mapped[str] = mapped_column(
        EncryptedString(aad="er_procedures.description"), nullable=False
    )
    performed_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    performed_by: Mapped[str | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    notes_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="er_procedures.notes")
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


class ErMedicationAdmin(Base):
    """Terapia somministrata in PS, append-only."""

    __tablename__ = "er_medication_admins"
    __table_args__ = (
        Index("ix_er_medications_access", "er_access_id", "administered_at"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    er_access_id: Mapped[str] = mapped_column(
        ForeignKey("er_accesses.id", ondelete="CASCADE"), nullable=False
    )
    drug_name_enc: Mapped[str] = mapped_column(
        EncryptedString(aad="er_medications.drug"), nullable=False
    )
    dose: Mapped[str] = mapped_column(String(80), nullable=False)
    route: Mapped[str] = mapped_column(String(40), nullable=False)
    administered_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    administered_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    notes_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="er_medications.notes")
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


class ErFamilyCommunication(Base):
    __tablename__ = "er_family_communications"
    __table_args__ = (
        Index("ix_er_family_access", "er_access_id", "occurred_at"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    er_access_id: Mapped[str] = mapped_column(
        ForeignKey("er_accesses.id", ondelete="CASCADE"), nullable=False
    )
    recipient_name: Mapped[str] = mapped_column(String(120), nullable=False)
    relationship: Mapped[str | None] = mapped_column(String(60))
    content_enc: Mapped[str] = mapped_column(
        EncryptedString(aad="er_family.content"), nullable=False
    )
    occurred_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    author_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


class ErClosure(Base, TimestampMixin):
    """Verbale di chiusura dell'accesso PS (esito e dati clinici)."""

    __tablename__ = "er_closures"
    __table_args__ = (
        UniqueConstraint("er_access_id", name="uq_er_closures_access"),
        CheckConstraint(
            enums.sql_in("outcome", enums.ER_CLOSURE_OUTCOMES), name="outcome"
        ),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    er_access_id: Mapped[str] = mapped_column(
        ForeignKey("er_accesses.id", ondelete="RESTRICT"), nullable=False
    )
    outcome: Mapped[str] = mapped_column(String(24), nullable=False)
    anamnesis_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="er_closures.anamnesis")
    )
    objective_exam_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="er_closures.objective_exam")
    )
    diagnosis_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="er_closures.diagnosis")
    )
    icd10_code: Mapped[str | None] = mapped_column(String(16))
    therapy_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="er_closures.therapy")
    )
    prognosis_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="er_closures.prognosis")
    )
    discharge_instructions_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="er_closures.instructions")
    )
    follow_up_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="er_closures.follow_up")
    )
    destination: Mapped[str | None] = mapped_column(String(160))
    discharge_type_id: Mapped[str | None] = mapped_column(
        ForeignKey("discharge_types.id", ondelete="RESTRICT")
    )
    closed_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    doctor_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    ticket_due: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    notes_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="er_closures.notes")
    )


__all__ = [
    "ErAccess",
    "ErAssignment",
    "ErClosure",
    "ErConsultation",
    "ErFamilyCommunication",
    "ErMedicationAdmin",
    "ErNote",
    "ErProcedure",
    "ErStateTransition",
    "ErTriage",
    "FastTrack",
    "TriageCode",
    "TriageRule",
]
