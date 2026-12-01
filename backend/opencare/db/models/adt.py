# SPDX-License-Identifier: AGPL-3.0-or-later
"""Modelli ADT (migrazione 0003_adt).

``encounters`` è il perno degli incontri: il ricovero è la sua estensione 1:1
tipizzata, come da docs/02-data-model.md §5. Il diario clinico è append-only
(trigger in migrazione) e le rettifiche si collegano con ``corrects_note_id``.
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
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from opencare.core.ids import new_ulid
from opencare.core.timeutil import utcnow
from opencare.db.base import Base, TimestampMixin
from opencare.db.types import EncryptedString
from opencare.domain import enums


class Encounter(Base, TimestampMixin):
    __tablename__ = "encounters"
    __table_args__ = (
        CheckConstraint(enums.sql_in("type", enums.ENCOUNTER_TYPES), name="type"),
        CheckConstraint(enums.sql_in("status", enums.ENCOUNTER_STATUSES), name="status"),
        Index("ix_encounters_patient", "patient_id", "started_at"),
        Index(
            "ix_encounters_open",
            "started_at",
            sqlite_where=text("status = 'OPEN'"),
        ),
        CheckConstraint("status <> 'CLOSED' OR ended_at IS NOT NULL", name="closed_needs_end"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    patient_id: Mapped[str] = mapped_column(
        ForeignKey("patients.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    type: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="OPEN", nullable=False, index=True)
    department_id: Mapped[str | None] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT")
    )
    primary_clinician_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    started_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )


class DischargeType(Base, TimestampMixin):
    """Catalogo delle modalità di dimissione (codice, esito, codice SDO)."""

    __tablename__ = "discharge_types"
    __table_args__ = (
        CheckConstraint(enums.sql_in("outcome", enums.DISCHARGE_OUTCOMES), name="outcome"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    name_key: Mapped[str] = mapped_column(String(120), nullable=False)
    outcome: Mapped[str] = mapped_column(String(24), nullable=False)
    sdo_code: Mapped[str | None] = mapped_column(String(8))
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Admission(Base, TimestampMixin):
    __tablename__ = "admissions"
    __table_args__ = (
        UniqueConstraint("encounter_id", name="uq_admissions_encounter"),
        CheckConstraint(
            enums.sql_in("admission_type", enums.ADMISSION_TYPES), name="admission_type"
        ),
        CheckConstraint(
            enums.sql_in("admission_source", enums.ADMISSION_SOURCES),
            name="admission_source",
        ),
        CheckConstraint(
            enums.sql_in("discharge_outcome", enums.DISCHARGE_OUTCOMES),
            name="discharge_outcome",
        ),
        CheckConstraint(enums.sql_in("sdo_status", enums.SDO_STATUSES), name="sdo_status"),
        Index(
            "ix_admissions_open",
            "admitted_at",
            sqlite_where=text("discharged_at IS NULL"),
        ),
        Index("ix_admissions_responsible", "responsible_doctor_id"),
        CheckConstraint(
            "discharged_at IS NULL OR discharged_at >= admitted_at",
            name="discharge_after_admission",
        ),
        CheckConstraint("los_days IS NULL OR los_days >= 0", name="los_days_positive"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    encounter_id: Mapped[str] = mapped_column(
        ForeignKey("encounters.id", ondelete="RESTRICT"), nullable=False
    )
    admission_type: Mapped[str] = mapped_column(String(24), nullable=False)
    admission_source: Mapped[str] = mapped_column(String(24), default="DIRECT", nullable=False)
    # L'accesso PS arriva con la migrazione 0004: la colonna resta senza FK.
    er_access_id: Mapped[str | None] = mapped_column(String(26))
    admitting_diagnosis_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="admissions.admitting_diagnosis")
    )
    icd10_admitting_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="admissions.icd10_admitting")
    )
    responsible_doctor_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    admitted_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    discharged_at: Mapped[datetime | None] = mapped_column(DateTime)
    discharge_type_id: Mapped[str | None] = mapped_column(
        ForeignKey("discharge_types.id", ondelete="RESTRICT")
    )
    discharge_outcome: Mapped[str | None] = mapped_column(String(24))
    discharge_diagnosis_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="admissions.discharge_diagnosis")
    )
    icd10_discharge_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="admissions.icd10_discharge")
    )
    los_days: Mapped[int | None] = mapped_column(Integer)
    sdo_status: Mapped[str] = mapped_column(String(16), default="DRAFT", nullable=False)
    discharge_notes_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="admissions.discharge_notes")
    )
    discharge_cancelled_at: Mapped[datetime | None] = mapped_column(DateTime)
    discharge_cancel_reason: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )


class BedAssignment(Base, TimestampMixin):
    __tablename__ = "bed_assignments"
    __table_args__ = (
        Index(
            "ux_bed_assignments_active_bed",
            "bed_id",
            unique=True,
            sqlite_where=text("to_at IS NULL"),
        ),
        Index("ix_bed_assignments_admission", "admission_id", "from_at"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    admission_id: Mapped[str] = mapped_column(
        ForeignKey("admissions.id", ondelete="CASCADE"), nullable=False
    )
    bed_id: Mapped[str] = mapped_column(ForeignKey("beds.id", ondelete="RESTRICT"), nullable=False)
    from_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    to_at: Mapped[datetime | None] = mapped_column(DateTime)
    assigned_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))


class Transfer(Base):
    __tablename__ = "transfers"
    __table_args__ = (Index("ix_transfers_admission", "admission_id", "occurred_at"),)

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    admission_id: Mapped[str] = mapped_column(
        ForeignKey("admissions.id", ondelete="RESTRICT"), nullable=False
    )
    from_department_id: Mapped[str | None] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT")
    )
    to_department_id: Mapped[str] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT"), nullable=False
    )
    from_bed_id: Mapped[str | None] = mapped_column(ForeignKey("beds.id", ondelete="RESTRICT"))
    to_bed_id: Mapped[str | None] = mapped_column(ForeignKey("beds.id", ondelete="RESTRICT"))
    occurred_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    approved_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


class Diagnosis(Base, TimestampMixin):
    __tablename__ = "diagnoses"
    __table_args__ = (
        CheckConstraint(enums.sql_in("coding_system", enums.CODING_SYSTEMS), name="coding_system"),
        CheckConstraint(enums.sql_in("kind", enums.DIAGNOSIS_KINDS), name="kind"),
        Index("ix_diagnoses_encounter", "encounter_id", "diagnosed_at"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    encounter_id: Mapped[str] = mapped_column(
        ForeignKey("encounters.id", ondelete="CASCADE"), nullable=False
    )
    coding_system: Mapped[str] = mapped_column(String(16), default="ICD10", nullable=False)
    code: Mapped[str] = mapped_column(String(16), nullable=False)
    description_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="diagnoses.description")
    )
    kind: Mapped[str] = mapped_column(String(24), default="PRIMARY", nullable=False)
    diagnosed_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    clinician_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )


class Intervention(Base, TimestampMixin):
    __tablename__ = "interventions"
    __table_args__ = (
        CheckConstraint(enums.sql_in("outcome", enums.INTERVENTION_OUTCOMES), name="outcome"),
        Index("ix_interventions_admission", "admission_id", "started_at"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    admission_id: Mapped[str] = mapped_column(
        ForeignKey("admissions.id", ondelete="CASCADE"), nullable=False
    )
    code: Mapped[str] = mapped_column(String(16), nullable=False)
    name_enc: Mapped[str] = mapped_column(EncryptedString(aad="interventions.name"), nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime)
    surgeon_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    theatre_room_id: Mapped[str | None] = mapped_column(ForeignKey("rooms.id", ondelete="RESTRICT"))
    outcome: Mapped[str | None] = mapped_column(String(16))
    notes_enc: Mapped[str | None] = mapped_column(EncryptedString(aad="interventions.notes"))
    created_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )


class ClinicalNote(Base):
    """Diario clinico append-only: rettifica tramite ``corrects_note_id``."""

    __tablename__ = "clinical_notes"
    __table_args__ = (
        CheckConstraint(enums.sql_in("note_type", enums.NOTE_TYPES), name="note_type"),
        Index("ix_clinical_notes_encounter", "encounter_id", "recorded_at"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    encounter_id: Mapped[str] = mapped_column(
        ForeignKey("encounters.id", ondelete="CASCADE"), nullable=False
    )
    note_type: Mapped[str] = mapped_column(String(24), default="PROGRESS", nullable=False)
    body_enc: Mapped[str] = mapped_column(
        EncryptedString(aad="clinical_notes.body"), nullable=False
    )
    corrects_note_id: Mapped[str | None] = mapped_column(
        ForeignKey("clinical_notes.id", ondelete="RESTRICT")
    )
    recorded_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    author_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    author_role: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


class Observation(Base):
    __tablename__ = "observations"
    __table_args__ = (
        CheckConstraint(enums.sql_in("kind", enums.OBSERVATION_KINDS), name="kind"),
        CheckConstraint(enums.sql_in("context", enums.OBSERVATION_CONTEXTS), name="context"),
        CheckConstraint("news2_score IS NULL OR news2_score BETWEEN 0 AND 21", name="news2_range"),
        CheckConstraint("gcs_total IS NULL OR gcs_total BETWEEN 3 AND 15", name="gcs_range"),
        Index("ix_observations_encounter", "encounter_id", "measured_at"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    encounter_id: Mapped[str] = mapped_column(
        ForeignKey("encounters.id", ondelete="CASCADE"), nullable=False
    )
    context: Mapped[str] = mapped_column(String(16), default="WARD", nullable=False)
    kind: Mapped[str] = mapped_column(String(24), default="VITAL_SIGNS", nullable=False)
    values_json_enc: Mapped[str] = mapped_column(
        EncryptedString(aad="observations.values_json"), nullable=False
    )
    measured_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    recorded_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    news2_score: Mapped[int | None] = mapped_column(Integer)
    is_abnormal: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    gcs_total: Mapped[int | None] = mapped_column(Integer)
    pain_nrs: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


class NursingHandover(Base):
    __tablename__ = "nursing_handovers"
    __table_args__ = (
        CheckConstraint(enums.sql_in("shift", enums.SHIFTS), name="shift"),
        Index("ix_nursing_handovers_encounter", "encounter_id", "recorded_at"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    encounter_id: Mapped[str] = mapped_column(
        ForeignKey("encounters.id", ondelete="CASCADE"), nullable=False
    )
    shift: Mapped[str] = mapped_column(String(8), nullable=False)
    body_enc: Mapped[str] = mapped_column(
        EncryptedString(aad="nursing_handovers.body"), nullable=False
    )
    needs_enc: Mapped[str | None] = mapped_column(EncryptedString(aad="nursing_handovers.needs"))
    recorded_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    author_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    received_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


__all__ = [
    "Admission",
    "BedAssignment",
    "ClinicalNote",
    "Diagnosis",
    "DischargeType",
    "Encounter",
    "Intervention",
    "NursingHandover",
    "Observation",
    "Transfer",
]
