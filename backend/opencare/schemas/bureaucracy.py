# SPDX-License-Identifier: AGPL-3.0-or-later
"""Schemi di burocrazia, protocollo, flussi e archivio."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from opencare.schemas.common import UtcDatetime


class ProtocolEntryOut(BaseModel):
    id: str
    scope: str
    year: int
    number: int
    formatted_number: str
    document_kind: str
    document_id: str | None = None
    patient_id: str | None = None
    registered_at: UtcDatetime
    registered_by: str
    registered_by_username: str | None = None
    chart_number: str | None = None
    last_name: str | None = None
    first_name: str | None = None


class SequenceOut(BaseModel):
    id: str
    scope: str
    year: int
    prefix: str
    next_value: int


class SequenceUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    prefix: str | None = Field(default=None, max_length=12)
    next_value: int | None = Field(default=None, ge=1)
    reason: str = Field(min_length=10, max_length=300)


class FlowBuildRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    period_start: date
    period_end: date
    format: str = Field(default="CSV", pattern="^(CSV|XML)$")


class FlowExportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    flow_type: str
    period_start: date
    period_end: date
    status: str
    format: str
    file_path: str | None
    sha256: str | None
    records_count: int
    errors_count: int
    validated_at: UtcDatetime | None
    closed_at: UtcDatetime | None
    created_at: UtcDatetime
    created_by: str


class FlowItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    record_type: str
    record_id: str
    payload: dict[str, Any]
    valid: bool


class FlowIssueOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    record_id: str | None
    severity: str
    field: str | None
    code: str
    detail: str | None


class FlowDetailOut(BaseModel):
    export: FlowExportOut
    items: list[FlowItemOut]
    issues: list[FlowIssueOut]


class NotificationCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    patient_id: str
    kind: str
    disease_code: str | None = Field(default=None, max_length=32)
    recipient: str = Field(min_length=2, max_length=160)
    document_id: str | None = None
    deadline_at: datetime | None = None
    notes: str | None = Field(default=None, max_length=4000)


class NotificationUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: str
    recipient: str | None = Field(default=None, min_length=2, max_length=160)
    notes: str | None = Field(default=None, max_length=4000)


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    patient_id: str
    kind: str
    disease_code: str | None
    notified_at: UtcDatetime
    recipient: str
    document_id: str | None
    status: str
    deadline_at: UtcDatetime | None
    notes: str | None
    created_at: UtcDatetime


class DeadlineUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: str = "DONE"
    due_at: datetime | None = None
    notes: str | None = Field(default=None, max_length=4000)


class DeadlineOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    kind: str
    reference_id: str | None
    due_at: UtcDatetime
    status: str
    owner_id: str | None
    completed_at: UtcDatetime | None
    notes: str | None


class ArchiveItemCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=3, max_length=200)
    category: str = Field(min_length=2, max_length=48)
    patient_id: str | None = None
    document_id: str | None = None
    retain_until: date | None = None
    notes: str | None = Field(default=None, max_length=4000)


class ArchiveItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    patient_id: str | None
    document_id: str | None
    title: str
    category: str
    storage_path: str | None
    sha256: str | None
    created_at: UtcDatetime
    retain_until: date | None
    retention_rule_id: str | None
    status: str
    notes: str | None


class ArchiveTagOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    code: str
    label_key: str


class TagCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=2, max_length=32)
    label_key: str | None = Field(default=None, max_length=120)


class TagLinkRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tags: list[str] = Field(min_length=1, max_length=20)


class RetentionRuleCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: str = Field(min_length=2, max_length=48)
    retention_years: int = Field(ge=1, le=100)
    disposal_action: str = Field(default="REVIEW", pattern="^(DELETE|ANONYMIZE|REVIEW)$")
    requires_approval: bool = True
    active: bool = True


class RetentionRuleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    category: str
    retention_years: int
    disposal_action: str
    requires_approval: bool
    active: bool


class RetentionRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    approved: bool = False


class RetentionRunOut(BaseModel):
    candidates: int
    pending_disposal: int
    disposed: int
    files_deleted: int
