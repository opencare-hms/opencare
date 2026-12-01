# SPDX-License-Identifier: AGPL-3.0-or-later
"""Modelli di laboratorio e diagnostica (migrazione 0009)."""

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


class LabTest(Base, TimestampMixin):
    __tablename__ = "lab_tests"
    __table_args__ = (
        UniqueConstraint("code", name="uq_lab_tests_code"),
        CheckConstraint(enums.sql_in("result_type", enums.LAB_RESULT_TYPES), name="result_type"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name_key: Mapped[str] = mapped_column(String(160), nullable=False)
    specimen: Mapped[str | None] = mapped_column(String(48))
    unit: Mapped[str | None] = mapped_column(String(24))
    result_type: Mapped[str] = mapped_column(String(12), default="NUMERIC", nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class LabReferenceRange(Base, TimestampMixin):
    __tablename__ = "lab_reference_ranges"
    __table_args__ = (
        CheckConstraint("age_min IS NULL OR age_min >= 0", name="age_min_positive"),
        CheckConstraint(
            "age_max IS NULL OR age_min IS NULL OR age_max >= age_min", name="age_order"
        ),
        Index("ix_lab_reference_ranges_test", "lab_test_id", "sex"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    lab_test_id: Mapped[str] = mapped_column(
        ForeignKey("lab_tests.id", ondelete="CASCADE"), nullable=False
    )
    sex: Mapped[str | None] = mapped_column(String(1))
    age_min: Mapped[int | None] = mapped_column(Integer)
    age_max: Mapped[int | None] = mapped_column(Integer)
    low: Mapped[Decimal | None] = mapped_column(Numeric(12, 4))
    high: Mapped[Decimal | None] = mapped_column(Numeric(12, 4))
    critical_low: Mapped[Decimal | None] = mapped_column(Numeric(12, 4))
    critical_high: Mapped[Decimal | None] = mapped_column(Numeric(12, 4))
    unit: Mapped[str | None] = mapped_column(String(24))


class ServiceRequest(Base, TimestampMixin):
    __tablename__ = "service_requests"
    __table_args__ = (
        CheckConstraint(enums.sql_in("kind", enums.SERVICE_REQUEST_KINDS), name="kind"),
        CheckConstraint(
            enums.sql_in("priority", enums.SERVICE_REQUEST_PRIORITIES), name="priority"
        ),
        CheckConstraint(
            enums.sql_in("status", enums.SERVICE_REQUEST_STATUSES), name="status"
        ),
        Index("ix_service_requests_worklist", "status", "priority", "requested_at"),
        Index("ix_service_requests_encounter", "encounter_id", "requested_at"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    encounter_id: Mapped[str | None] = mapped_column(
        ForeignKey("encounters.id", ondelete="RESTRICT")
    )
    kind: Mapped[str] = mapped_column(String(16), default="LAB", nullable=False)
    priority: Mapped[str] = mapped_column(String(12), default="ROUTINE", nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="REQUESTED", nullable=False)
    requested_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    requested_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    clinical_question_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="service_requests.clinical_question")
    )
    er_access_id: Mapped[str | None] = mapped_column(
        ForeignKey("er_accesses.id", ondelete="SET NULL")
    )
    triage_priority: Mapped[int | None] = mapped_column(Integer)
    cancellation_reason_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="service_requests.cancellation_reason")
    )


class ServiceRequestItem(Base, TimestampMixin):
    __tablename__ = "service_request_items"
    __table_args__ = (
        CheckConstraint(
            enums.sql_in("status", enums.SERVICE_REQUEST_STATUSES), name="status"
        ),
        Index("ix_service_request_items_request", "request_id"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    request_id: Mapped[str] = mapped_column(
        ForeignKey("service_requests.id", ondelete="CASCADE"), nullable=False
    )
    lab_test_id: Mapped[str] = mapped_column(
        ForeignKey("lab_tests.id", ondelete="RESTRICT"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(16), default="REQUESTED", nullable=False)
    specimen_barcode: Mapped[str | None] = mapped_column(String(48))
    collected_at: Mapped[datetime | None] = mapped_column(DateTime)
    collected_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))


class LabResult(Base, TimestampMixin):
    __tablename__ = "lab_results"
    __table_args__ = (
        UniqueConstraint("request_item_id", name="uq_lab_results_item"),
        CheckConstraint(enums.sql_in("flag", enums.LAB_FLAGS), name="flag"),
        Index("ix_lab_results_time", "resulted_at"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    request_item_id: Mapped[str] = mapped_column(
        ForeignKey("service_request_items.id", ondelete="CASCADE"), nullable=False
    )
    value_numeric: Mapped[Decimal | None] = mapped_column(Numeric(14, 4))
    value_text_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="lab_results.value_text")
    )
    unit: Mapped[str | None] = mapped_column(String(24))
    flag: Mapped[str] = mapped_column(String(16), default="NORMAL", nullable=False)
    reference_snapshot: Mapped[str | None] = mapped_column(Text)
    resulted_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    entered_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    validated_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    validated_at: Mapped[datetime | None] = mapped_column(DateTime)
    report_version_id: Mapped[str | None] = mapped_column(String(26))


class ImagingStudy(Base, TimestampMixin):
    __tablename__ = "imaging_studies"
    __table_args__ = (
        CheckConstraint(
            enums.sql_in("modality", enums.IMAGING_MODALITIES), name="modality"
        ),
        Index("ix_imaging_studies_encounter", "encounter_id", "performed_at"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    encounter_id: Mapped[str] = mapped_column(
        ForeignKey("encounters.id", ondelete="RESTRICT"), nullable=False
    )
    modality: Mapped[str] = mapped_column(String(12), nullable=False)
    body_part: Mapped[str] = mapped_column(String(120), nullable=False)
    performed_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    technician_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    report_id: Mapped[str | None] = mapped_column(
        ForeignKey("reports.id", ondelete="SET NULL")
    )
    storage_path: Mapped[str | None] = mapped_column(String(255))


class ImagingAttachment(Base):
    __tablename__ = "imaging_attachments"
    __table_args__ = (Index("ix_imaging_attachments_study", "study_id"),)

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    study_id: Mapped[str] = mapped_column(
        ForeignKey("imaging_studies.id", ondelete="CASCADE"), nullable=False
    )
    storage_path: Mapped[str] = mapped_column(String(255), nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    media_type: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    created_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
