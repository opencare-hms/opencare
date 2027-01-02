# SPDX-License-Identifier: AGPL-3.0-or-later
"""Modelli del reparto di radiologia (migrazione 0013).

Il percorso di un esame è tracciato in tre passaggi distinti:

* ``RadiologyRequest`` — la prescrizione: chi l'ha chiesta, per quale paziente,
  con quale priorità e da quale contesto (PS, ricovero, ambulatorio).
* ``RadiologyStudy`` — l'esecuzione tecnica: sala, tecnico, dose, mezzo di
  contrasto, numero di immagini.
* ``RadiologyReport`` — la refertazione: bozza, firma, eventuale repere critico
  con traccia della comunicazione al clinico richiedente.

I campi clinici in testo libero sono cifrati a riposo con ``EncryptedString``.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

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
)
from sqlalchemy.orm import Mapped, mapped_column

from opencare.core.ids import new_ulid
from opencare.core.timeutil import utcnow
from opencare.db.base import Base, TimestampMixin
from opencare.db.types import EncryptedString
from opencare.domain import enums

RADIOLOGY_PRIORITIES: tuple[str, ...] = enums.SERVICE_REQUEST_PRIORITIES

# Ciclo di vita della richiesta. ``REPORTED`` è lo stato finale utile: il
# referto è firmato e disponibile in cartella.
RADIOLOGY_REQUEST_STATUSES: tuple[str, ...] = (
    "REQUESTED",
    "SCHEDULED",
    "ARRIVED",
    "IN_PROGRESS",
    "COMPLETED",
    "REPORTED",
    "CANCELLED",
    "REJECTED",
)

RADIOLOGY_STUDY_STATUSES: tuple[str, ...] = ("ACQUIRED", "REPORTED")
RADIOLOGY_REPORT_STATUSES: tuple[str, ...] = ("DRAFT", "FINAL")


class RadiologyExam(Base, TimestampMixin):
    """Voce del catalogo: ``RX TORACE 2 PROIEZIONI``, ``TC ENCEFALO``…"""

    __tablename__ = "radiology_exams"
    __table_args__ = (
        UniqueConstraint("code", name="uq_radiology_exams_code"),
        CheckConstraint(
            enums.sql_in("modality", enums.IMAGING_MODALITIES), name="modality"
        ),
        Index("ix_radiology_exams_modality", "modality", "active"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    modality: Mapped[str] = mapped_column(String(12), nullable=False)
    body_part: Mapped[str] = mapped_column(String(120), nullable=False)
    contrast_required: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    duration_minutes: Mapped[int] = mapped_column(Integer, default=15, nullable=False)
    preparation_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="radiology_exams.preparation")
    )
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class RadiologyRequest(Base, TimestampMixin):
    """Richiesta di esame radiologico avanzata dal clinico."""

    __tablename__ = "radiology_requests"
    __table_args__ = (
        CheckConstraint(
            enums.sql_in("priority", RADIOLOGY_PRIORITIES), name="priority"
        ),
        CheckConstraint(
            enums.sql_in("status", RADIOLOGY_REQUEST_STATUSES), name="status"
        ),
        Index("ix_radiology_requests_patient", "patient_id", "requested_at"),
        Index("ix_radiology_requests_queue", "status", "priority", "requested_at"),
        Index("ix_radiology_requests_encounter", "encounter_id"),
        Index("ix_radiology_requests_er", "er_access_id"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    patient_id: Mapped[str] = mapped_column(
        ForeignKey("patients.id", ondelete="RESTRICT"), nullable=False
    )
    encounter_id: Mapped[str | None] = mapped_column(
        ForeignKey("encounters.id", ondelete="RESTRICT")
    )
    er_access_id: Mapped[str | None] = mapped_column(
        ForeignKey("er_accesses.id", ondelete="RESTRICT")
    )
    exam_id: Mapped[str] = mapped_column(
        ForeignKey("radiology_exams.id", ondelete="RESTRICT"), nullable=False
    )
    priority: Mapped[str] = mapped_column(String(12), default="ROUTINE", nullable=False)
    status: Mapped[str] = mapped_column(
        String(16), default="REQUESTED", nullable=False
    )
    clinical_question_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="radiology_requests.clinical_question")
    )
    requested_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    requested_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow
    )
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime)
    room_id: Mapped[str | None] = mapped_column(
        ForeignKey("rooms.id", ondelete="SET NULL")
    )
    cancelled_reason_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="radiology_requests.cancelled_reason")
    )
    notes_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="radiology_requests.notes")
    )


class RadiologyReportTemplate(Base, TimestampMixin):
    """Modello di referto: testo pronto da richiamare in refertazione.

    Non contiene dati del paziente: è un testo riutilizzabile per tipo di esame.
    ``exam_id`` può essere vuoto per un modello valido per tutta la modalità.
    """

    __tablename__ = "radiology_report_templates"
    __table_args__ = (
        Index("ix_radiology_report_templates_modality", "modality", "active"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    modality: Mapped[str | None] = mapped_column(String(12))
    exam_id: Mapped[str | None] = mapped_column(
        ForeignKey("radiology_exams.id", ondelete="SET NULL")
    )
    technique: Mapped[str | None] = mapped_column(Text)
    findings: Mapped[str | None] = mapped_column(Text)
    impression: Mapped[str | None] = mapped_column(Text)
    recommendation: Mapped[str | None] = mapped_column(Text)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class RadiologyStudy(Base, TimestampMixin):
    """Esecuzione tecnica dell'esame, legata alla richiesta."""

    __tablename__ = "radiology_studies"
    __table_args__ = (
        UniqueConstraint("request_id", name="uq_radiology_studies_request"),
        UniqueConstraint("accession_number", name="uq_radiology_studies_accession"),
        UniqueConstraint("orthanc_study_id", name="uq_radiology_studies_orthanc"),
        CheckConstraint(
            enums.sql_in("status", RADIOLOGY_STUDY_STATUSES), name="status"
        ),
        Index("ix_radiology_studies_performed", "performed_at"),
        Index("ix_radiology_studies_room", "room_id", "performed_at"),
        Index("ix_radiology_studies_assigned", "assigned_radiologist_id"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    request_id: Mapped[str] = mapped_column(
        ForeignKey("radiology_requests.id", ondelete="CASCADE"), nullable=False
    )
    accession_number: Mapped[str] = mapped_column(String(48), nullable=False)
    modality: Mapped[str] = mapped_column(String(12), nullable=False)
    body_part: Mapped[str] = mapped_column(String(120), nullable=False)
    performed_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow
    )
    technologist_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    # Radiologo che ha preso in carico l'esame: evita che due persone
    # scrivano la stessa bozza nello stesso momento.
    assigned_radiologist_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    room_id: Mapped[str | None] = mapped_column(
        ForeignKey("rooms.id", ondelete="SET NULL")
    )
    equipment: Mapped[str | None] = mapped_column(String(80))
    contrast_used: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    contrast_agent: Mapped[str | None] = mapped_column(String(80))
    images_count: Mapped[int | None] = mapped_column(Integer)
    dose_dlp: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    status: Mapped[str] = mapped_column(
        String(16), default="ACQUIRED", nullable=False
    )
    notes_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="radiology_studies.notes")
    )
    # Identificativo dello studio sul server Orthanc, se importato da lì.
    orthanc_study_id: Mapped[str | None] = mapped_column(String(64))


class RadiologyReport(Base, TimestampMixin):
    """Referto radiologico: bozza modificabile finché non viene firmata."""

    __tablename__ = "radiology_reports"
    __table_args__ = (
        UniqueConstraint("study_id", name="uq_radiology_reports_study"),
        CheckConstraint(
            enums.sql_in("status", RADIOLOGY_REPORT_STATUSES), name="status"
        ),
        CheckConstraint(
            "status <> 'FINAL' OR signed_at IS NOT NULL", name="final_needs_signature"
        ),
        Index("ix_radiology_reports_radiologist", "radiologist_id", "created_at"),
        Index("ix_radiology_reports_critical", "critical_finding", "status"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    study_id: Mapped[str] = mapped_column(
        ForeignKey("radiology_studies.id", ondelete="CASCADE"), nullable=False
    )
    radiologist_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    technique_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="radiology_reports.technique")
    )
    findings_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="radiology_reports.findings")
    )
    impression_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="radiology_reports.impression")
    )
    recommendation_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="radiology_reports.recommendation")
    )
    comparison_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="radiology_reports.comparison")
    )
    critical_finding: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    critical_notified_at: Mapped[datetime | None] = mapped_column(DateTime)
    critical_notified_to_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="radiology_reports.critical_notified_to")
    )
    addendum_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="radiology_reports.addendum")
    )
    status: Mapped[str] = mapped_column(String(12), default="DRAFT", nullable=False)
    signed_at: Mapped[datetime | None] = mapped_column(DateTime)
