# SPDX-License-Identifier: AGPL-3.0-or-later
"""Modelli di burocrazia, protocollo, flussi e archivio (migrazione 0007)."""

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
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from opencare.core.ids import new_ulid
from opencare.core.timeutil import utcnow
from opencare.db.base import Base, TimestampMixin
from opencare.db.types import EncryptedString
from opencare.domain import enums


class ProtocolEntry(Base):
    """Voce del registro di protocollo: immutabile (trigger)."""

    __tablename__ = "protocol_entries"
    __table_args__ = (
        UniqueConstraint("scope", "year", "number", name="uq_protocol_entries_number"),
        CheckConstraint("number >= 1", name="number_positive"),
        Index("ix_protocol_entries_period", "year", "scope", "registered_at"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    scope: Mapped[str] = mapped_column(String(16), nullable=False)
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    number: Mapped[int] = mapped_column(Integer, nullable=False)
    formatted_number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    document_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    document_id: Mapped[str | None] = mapped_column(
        ForeignKey("clinical_documents.id", ondelete="RESTRICT")
    )
    patient_id: Mapped[str | None] = mapped_column(
        ForeignKey("patients.id", ondelete="RESTRICT")
    )
    registered_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    registered_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )


class FlowExport(Base, TimestampMixin):
    __tablename__ = "flow_exports"
    __table_args__ = (
        CheckConstraint(enums.sql_in("flow_type", enums.FLOW_TYPES), name="flow_type"),
        CheckConstraint(enums.sql_in("status", enums.FLOW_STATUSES), name="status"),
        CheckConstraint(enums.sql_in("format", enums.FLOW_FORMATS), name="format"),
        CheckConstraint("period_end >= period_start", name="period_order"),
        Index("ix_flow_exports_period", "flow_type", "period_start"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    flow_type: Mapped[str] = mapped_column(String(24), nullable=False)
    period_start: Mapped[date] = mapped_column(Date, nullable=False)
    period_end: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="DRAFT", nullable=False)
    format: Mapped[str] = mapped_column(String(8), default="CSV", nullable=False)
    file_path: Mapped[str | None] = mapped_column(String(255))
    sha256: Mapped[str | None] = mapped_column(String(64))
    records_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    errors_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    validated_at: Mapped[datetime | None] = mapped_column(DateTime)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )


class FlowExportItem(Base):
    __tablename__ = "flow_export_items"
    __table_args__ = (Index("ix_flow_export_items_export", "export_id"),)

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    export_id: Mapped[str] = mapped_column(
        ForeignKey("flow_exports.id", ondelete="CASCADE"), nullable=False
    )
    record_type: Mapped[str] = mapped_column(String(32), nullable=False)
    record_id: Mapped[str] = mapped_column(String(26), nullable=False)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False)
    valid: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    @property
    def payload(self) -> dict:
        import json

        return json.loads(self.payload_json)


class FlowIssue(Base):
    __tablename__ = "flow_issues"
    __table_args__ = (
        CheckConstraint(
            enums.sql_in("severity", enums.FLOW_ISSUE_SEVERITIES), name="severity"
        ),
        Index("ix_flow_issues_export", "export_id", "severity"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    export_id: Mapped[str] = mapped_column(
        ForeignKey("flow_exports.id", ondelete="CASCADE"), nullable=False
    )
    record_id: Mapped[str | None] = mapped_column(String(26))
    severity: Mapped[str] = mapped_column(String(8), nullable=False)
    field: Mapped[str | None] = mapped_column(String(64))
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    detail: Mapped[str | None] = mapped_column(String(255))


class MandatoryNotification(Base, TimestampMixin):
    __tablename__ = "mandatory_notifications"
    __table_args__ = (
        CheckConstraint(enums.sql_in("kind", enums.NOTIFICATION_KINDS), name="kind"),
        CheckConstraint(
            enums.sql_in("status", enums.NOTIFICATION_STATUSES), name="status"
        ),
        Index("ix_mandatory_notifications_patient", "patient_id", "notified_at"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    patient_id: Mapped[str] = mapped_column(
        ForeignKey("patients.id", ondelete="RESTRICT"), nullable=False
    )
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    disease_code: Mapped[str | None] = mapped_column(String(32))
    notified_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    recipient: Mapped[str] = mapped_column(String(160), nullable=False)
    document_id: Mapped[str | None] = mapped_column(
        ForeignKey("clinical_documents.id", ondelete="SET NULL")
    )
    status: Mapped[str] = mapped_column(String(16), default="DRAFT", nullable=False)
    deadline_at: Mapped[datetime | None] = mapped_column(DateTime)
    notes_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="mandatory_notifications.notes")
    )
    created_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )

    @property
    def notes(self) -> str | None:
        return self.notes_enc


class ComplianceDeadline(Base, TimestampMixin):
    __tablename__ = "compliance_deadlines"
    __table_args__ = (
        CheckConstraint(enums.sql_in("kind", enums.DEADLINE_KINDS), name="kind"),
        CheckConstraint(enums.sql_in("status", enums.DEADLINE_STATUSES), name="status"),
        Index("ix_compliance_deadlines_due", "status", "due_at"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    kind: Mapped[str] = mapped_column(String(24), nullable=False)
    reference_id: Mapped[str | None] = mapped_column(String(26))
    due_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="OPEN", nullable=False)
    owner_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)
    notes_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="compliance_deadlines.notes")
    )

    @property
    def notes(self) -> str | None:
        return self.notes_enc


class ArchiveTag(Base):
    __tablename__ = "archive_tags"

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    label_key: Mapped[str] = mapped_column(String(120), nullable=False)


class ArchiveItem(Base):
    __tablename__ = "archive_items"
    __table_args__ = (
        CheckConstraint(enums.sql_in("status", enums.ARCHIVE_STATUSES), name="status"),
        Index("ix_archive_items_patient", "patient_id", "created_at"),
        Index("ix_archive_items_retention", "status", "retain_until"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    patient_id: Mapped[str | None] = mapped_column(
        ForeignKey("patients.id", ondelete="RESTRICT")
    )
    document_id: Mapped[str | None] = mapped_column(
        ForeignKey("clinical_documents.id", ondelete="RESTRICT")
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(48), nullable=False)
    storage_path: Mapped[str | None] = mapped_column(String(255))
    sha256: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    retain_until: Mapped[date | None] = mapped_column(Date)
    retention_rule_id: Mapped[str | None] = mapped_column(
        ForeignKey("retention_rules.id", ondelete="SET NULL")
    )
    status: Mapped[str] = mapped_column(String(24), default="ACTIVE", nullable=False)
    notes_enc: Mapped[str | None] = mapped_column(EncryptedString(aad="archive_items.notes"))
    created_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )

    @property
    def notes(self) -> str | None:
        return self.notes_enc


class ArchiveItemTag(Base):
    __tablename__ = "archive_item_tags"

    archive_item_id: Mapped[str] = mapped_column(
        ForeignKey("archive_items.id", ondelete="CASCADE"), primary_key=True
    )
    tag_id: Mapped[str] = mapped_column(
        ForeignKey("archive_tags.id", ondelete="CASCADE"), primary_key=True
    )


class RetentionRule(Base, TimestampMixin):
    __tablename__ = "retention_rules"
    __table_args__ = (
        CheckConstraint(
            enums.sql_in("disposal_action", enums.RETENTION_ACTIONS),
            name="disposal_action",
        ),
        CheckConstraint("retention_years >= 1", name="retention_positive"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    category: Mapped[str] = mapped_column(String(48), unique=True, nullable=False)
    retention_years: Mapped[int] = mapped_column(Integer, nullable=False)
    disposal_action: Mapped[str] = mapped_column(String(16), default="REVIEW", nullable=False)
    requires_approval: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
