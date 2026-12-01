# SPDX-License-Identifier: AGPL-3.0-or-later
"""Modelli di documenti clinici e modulistica (migrazione 0006_documents).

Un documento nasce da una versione pubblicata di un modello; ogni modifica è
una nuova ``document_version`` con HTML congelato e hash. L'emissione assegna
il protocollo, la firma produce un PDF archiviato.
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


class DocumentTemplate(Base, TimestampMixin):
    __tablename__ = "document_templates"
    __table_args__ = (
        CheckConstraint(
            enums.sql_in("category", enums.DOCUMENT_TEMPLATE_CATEGORIES),
            name="category",
        ),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name_key: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(24), default="CLINICAL", nullable=False)
    language: Mapped[str] = mapped_column(String(8), default="it", nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    current_version_id: Mapped[str | None] = mapped_column(String(26))


class DocumentTemplateVersion(Base):
    __tablename__ = "document_template_versions"
    __table_args__ = (
        UniqueConstraint("template_id", "version_no", name="uq_document_template_versions"),
        CheckConstraint("version_no >= 1", name="version_positive"),
        Index("ix_document_template_versions_template", "template_id", "version_no"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    template_id: Mapped[str] = mapped_column(
        ForeignKey("document_templates.id", ondelete="CASCADE"), nullable=False
    )
    version_no: Mapped[int] = mapped_column(Integer, nullable=False)
    body_jinja: Mapped[str] = mapped_column(Text, nullable=False)
    variables_schema_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    header_html: Mapped[str | None] = mapped_column(Text)
    footer_html: Mapped[str | None] = mapped_column(Text)
    logo_path: Mapped[str | None] = mapped_column(String(255))
    published: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    created_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )


class ClinicalDocument(Base, TimestampMixin):
    __tablename__ = "clinical_documents"
    __table_args__ = (
        CheckConstraint(enums.sql_in("status", enums.DOCUMENT_STATUSES), name="status"),
        CheckConstraint(enums.sql_in("kind", enums.DOCUMENT_KINDS), name="kind"),
        Index("ix_clinical_documents_patient", "patient_id", "created_at"),
        Index("ix_clinical_documents_status", "status", "created_at"),
        Index(
            "uq_clinical_documents_protocol",
            "protocol_number",
            unique=True,
        ),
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
    kind: Mapped[str] = mapped_column(String(24), default="OTHER", nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="DRAFT", nullable=False)
    template_version_id: Mapped[str] = mapped_column(
        ForeignKey("document_template_versions.id", ondelete="RESTRICT"), nullable=False
    )
    protocol_number: Mapped[str | None] = mapped_column(String(32))
    current_version_id: Mapped[str | None] = mapped_column(String(26))
    created_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )


class DocumentVersion(Base):
    __tablename__ = "document_versions"
    __table_args__ = (
        UniqueConstraint("document_id", "version_no", name="uq_document_versions_number"),
        CheckConstraint(enums.sql_in("status", enums.DOCUMENT_STATUSES), name="status"),
        CheckConstraint("version_no >= 1", name="version_positive"),
        CheckConstraint("length(body_hash) = 64", name="body_hash_sha256"),
        Index("ix_document_versions_document", "document_id", "version_no"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    document_id: Mapped[str] = mapped_column(
        ForeignKey("clinical_documents.id", ondelete="CASCADE"), nullable=False
    )
    version_no: Mapped[int] = mapped_column(Integer, nullable=False)
    rendered_html_enc: Mapped[str] = mapped_column(
        EncryptedString(aad="document_versions.rendered_html")
    )
    data_json_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="document_versions.data")
    )
    body_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="DRAFT", nullable=False)
    rectification_reason_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="document_versions.rectification_reason")
    )
    author_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


class DocumentSignature(Base):
    __tablename__ = "document_signatures"
    __table_args__ = (
        UniqueConstraint("document_version_id", name="uq_document_signatures_version"),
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
    document_version_id: Mapped[str] = mapped_column(
        ForeignKey("document_versions.id", ondelete="RESTRICT"), nullable=False
    )
    signature_method: Mapped[str] = mapped_column(String(16), nullable=False)
    signer_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    signer_role: Mapped[str | None] = mapped_column(String(64))
    document_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    hash_algorithm: Mapped[str] = mapped_column(String(16), default="SHA-256", nullable=False)
    signed_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    capture_id: Mapped[str | None] = mapped_column(
        ForeignKey("signature_captures.id", ondelete="RESTRICT")
    )
    ip: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


class DocumentArtifact(Base):
    __tablename__ = "document_artifacts"
    __table_args__ = (
        CheckConstraint(enums.sql_in("kind", enums.ARTIFACT_KINDS), name="kind"),
        CheckConstraint("length(sha256) = 64", name="sha256_length"),
        Index("ix_document_artifacts_version", "document_version_id", "generated_at"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    document_version_id: Mapped[str] = mapped_column(
        ForeignKey("document_versions.id", ondelete="RESTRICT"), nullable=False
    )
    kind: Mapped[str] = mapped_column(String(16), default="PDF", nullable=False)
    storage_path: Mapped[str] = mapped_column(String(255), nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    generated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    renderer: Mapped[str] = mapped_column(String(64), nullable=False)


class SignatureCapture(Base):
    __tablename__ = "signature_captures"
    __table_args__ = (
        CheckConstraint("length(sha256) = 64", name="sha256_length"),
        Index("ix_signature_captures_patient", "patient_id", "captured_at"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    patient_id: Mapped[str] = mapped_column(
        ForeignKey("patients.id", ondelete="RESTRICT"), nullable=False
    )
    image_path: Mapped[str] = mapped_column(String(255), nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    device_info: Mapped[str | None] = mapped_column(String(160))
    captured_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    captured_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )


__all__ = [
    "ClinicalDocument",
    "DocumentArtifact",
    "DocumentSignature",
    "DocumentTemplate",
    "DocumentTemplateVersion",
    "DocumentVersion",
    "SignatureCapture",
]
