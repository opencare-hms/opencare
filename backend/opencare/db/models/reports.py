# SPDX-License-Identifier: AGPL-3.0-or-later
"""Modelli della refertazione (migrazione 0005_reports).

Il referto è un contenitore stabile; ogni modifica è una nuova
``report_version``. Dopo la firma la versione diventa immutabile (trigger) e il
PDF archiviato ne certifica contenuto e hash.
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
)
from sqlalchemy.orm import Mapped, mapped_column

from opencare.core.ids import new_ulid
from opencare.core.timeutil import utcnow
from opencare.db.base import Base, TimestampMixin
from opencare.db.types import EncryptedString
from opencare.domain import enums


class ReportTemplate(Base, TimestampMixin):
    __tablename__ = "report_templates"
    __table_args__ = (
        CheckConstraint(enums.sql_in("kind", enums.REPORT_KINDS), name="kind"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    code: Mapped[str] = mapped_column(String(48), unique=True, nullable=False)
    name_key: Mapped[str] = mapped_column(String(160), nullable=False)
    specialty: Mapped[str | None] = mapped_column(String(80))
    kind: Mapped[str] = mapped_column(String(24), nullable=False)
    schema_json: Mapped[str] = mapped_column(Text, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Report(Base, TimestampMixin):
    __tablename__ = "reports"
    __table_args__ = (
        CheckConstraint(enums.sql_in("status", enums.REPORT_STATUSES), name="status"),
        CheckConstraint(enums.sql_in("kind", enums.REPORT_KINDS), name="kind"),
        UniqueConstraint("source_type", "source_id", name="uq_reports_source"),
        Index("ix_reports_patient", "patient_id", "created_at"),
        Index("ix_reports_encounter", "encounter_id"),
        Index("ix_reports_status", "status", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    patient_id: Mapped[str] = mapped_column(
        ForeignKey("patients.id", ondelete="RESTRICT"), nullable=False
    )
    encounter_id: Mapped[str | None] = mapped_column(
        ForeignKey("encounters.id", ondelete="RESTRICT")
    )
    kind: Mapped[str] = mapped_column(String(24), default="GENERAL", nullable=False)
    template_id: Mapped[str | None] = mapped_column(
        ForeignKey("report_templates.id", ondelete="RESTRICT")
    )
    status: Mapped[str] = mapped_column(String(24), default="DRAFT", nullable=False)
    # Riferimento circolare alla versione corrente: FK applicativa, non SQL.
    current_version_id: Mapped[str | None] = mapped_column(String(26))
    created_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    source_type: Mapped[str | None] = mapped_column(String(24))
    source_id: Mapped[str | None] = mapped_column(String(26))


class ReportVersion(Base):
    __tablename__ = "report_versions"
    __table_args__ = (
        UniqueConstraint("report_id", "version_no", name="uq_report_versions_number"),
        CheckConstraint(enums.sql_in("status", enums.REPORT_STATUSES), name="status"),
        CheckConstraint("version_no >= 1", name="version_positive"),
        CheckConstraint("length(body_hash) = 64", name="body_hash_sha256"),
        Index("ix_report_versions_report", "report_id", "version_no"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    report_id: Mapped[str] = mapped_column(
        ForeignKey("reports.id", ondelete="CASCADE"), nullable=False
    )
    version_no: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="DRAFT", nullable=False)
    content_json_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="report_versions.content")
    )
    plain_text_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="report_versions.plain_text")
    )
    body_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    diagnosis_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="report_versions.diagnosis")
    )
    icd10_code: Mapped[str | None] = mapped_column(String(16))
    addendum_of_version_id: Mapped[str | None] = mapped_column(
        ForeignKey("report_versions.id", ondelete="RESTRICT")
    )
    rectification_reason_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="report_versions.rectification_reason")
    )
    author_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


class ReportSignature(Base):
    __tablename__ = "report_signatures"
    __table_args__ = (
        UniqueConstraint("report_version_id", name="uq_report_signatures_version"),
        CheckConstraint(
            enums.sql_in("signature_method", enums.SIGNATURE_METHODS),
            name="signature_method",
        ),
        CheckConstraint(
            enums.sql_in("hash_algorithm", enums.HASH_ALGORITHMS), name="hash_algorithm"
        ),
        CheckConstraint("length(document_hash) = 64", name="document_hash_sha256"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    report_version_id: Mapped[str] = mapped_column(
        ForeignKey("report_versions.id", ondelete="RESTRICT"), nullable=False
    )
    signature_method: Mapped[str] = mapped_column(String(16), nullable=False)
    signer_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    signer_role: Mapped[str | None] = mapped_column(String(64))
    document_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    hash_algorithm: Mapped[str] = mapped_column(String(16), default="SHA-256", nullable=False)
    plugin_payload_json: Mapped[str | None] = mapped_column(Text)
    signed_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    ip: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


class ReportArtifact(Base):
    __tablename__ = "report_artifacts"
    __table_args__ = (
        CheckConstraint(enums.sql_in("kind", enums.ARTIFACT_KINDS), name="kind"),
        CheckConstraint("length(sha256) = 64", name="sha256_length"),
        Index("ix_report_artifacts_version", "report_version_id", "generated_at"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    report_version_id: Mapped[str] = mapped_column(
        ForeignKey("report_versions.id", ondelete="RESTRICT"), nullable=False
    )
    kind: Mapped[str] = mapped_column(String(16), default="PDF", nullable=False)
    storage_path: Mapped[str] = mapped_column(String(255), nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    generated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    renderer: Mapped[str] = mapped_column(String(64), nullable=False)


class ReportDelivery(Base):
    __tablename__ = "report_deliveries"
    __table_args__ = (
        CheckConstraint(
            enums.sql_in("channel", enums.DELIVERY_CHANNELS), name="channel"
        ),
        Index("ix_report_deliveries_report", "report_id", "delivered_at"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    report_id: Mapped[str] = mapped_column(
        ForeignKey("reports.id", ondelete="CASCADE"), nullable=False
    )
    report_version_id: Mapped[str] = mapped_column(
        ForeignKey("report_versions.id", ondelete="RESTRICT"), nullable=False
    )
    channel: Mapped[str] = mapped_column(String(16), nullable=False)
    recipient_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="report_deliveries.recipient")
    )
    delivered_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    delivered_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    acknowledgement: Mapped[str | None] = mapped_column(String(160))
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


__all__ = [
    "Report",
    "ReportArtifact",
    "ReportDelivery",
    "ReportSignature",
    "ReportTemplate",
    "ReportVersion",
]
