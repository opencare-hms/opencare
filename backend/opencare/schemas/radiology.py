# SPDX-License-Identifier: AGPL-3.0-or-later
"""Schemi del reparto di radiologia."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from opencare.schemas.common import UtcDatetime


class ExamCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=3, max_length=160)
    modality: str = Field(pattern="^(RX|CT|MR|US|MAMMO|OTHER)$")
    body_part: str = Field(min_length=2, max_length=120)
    contrast_required: bool = False
    duration_minutes: int = Field(default=15, ge=5, le=240)
    preparation: str | None = Field(default=None, max_length=2000)
    active: bool = True


class ExamUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=3, max_length=160)
    modality: str | None = Field(default=None, pattern="^(RX|CT|MR|US|MAMMO|OTHER)$")
    body_part: str | None = Field(default=None, min_length=2, max_length=120)
    contrast_required: bool | None = None
    duration_minutes: int | None = Field(default=None, ge=5, le=240)
    preparation: str | None = Field(default=None, max_length=2000)
    active: bool | None = None


class ExamOut(BaseModel):
    id: str
    code: str
    name: str
    modality: str
    body_part: str
    contrast_required: bool
    duration_minutes: int
    preparation: str | None
    active: bool


class RequestCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    patient_id: str
    exam_id: str
    priority: str = Field(default="ROUTINE", pattern="^(ROUTINE|URGENT|STAT)$")
    clinical_question: str | None = Field(default=None, min_length=3, max_length=2000)
    encounter_id: str | None = None
    er_access_id: str | None = None
    notes: str | None = Field(default=None, max_length=2000)


class RequestOut(BaseModel):
    id: str
    patient_id: str
    patient_name: str
    chart_number: str | None = None
    encounter_id: str | None = None
    er_access_id: str | None = None
    exam_id: str
    exam_code: str
    exam_name: str
    modality: str
    body_part: str
    priority: str
    status: str
    clinical_question: str | None
    requested_at: UtcDatetime
    scheduled_at: UtcDatetime | None
    room_id: str | None
    room_name: str | None
    requested_by_name: str | None
    origin: str
    origin_label: str
    study_id: str | None = None
    accession_number: str | None = None
    performed_at: UtcDatetime | None = None
    report_status: str | None = None
    report_id: str | None = None
    critical_finding: bool = False
    critical_notified_at: UtcDatetime | None = None
    cancelled_reason: str | None = None
    waiting_minutes: int | None = None
    notes: str | None = None
    assigned_radiologist_id: str | None = None
    assigned_radiologist_name: str | None = None


class ScheduleRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scheduled_at: datetime
    room_id: str | None = None
    notes: str | None = Field(default=None, max_length=2000)


class StartRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    room_id: str | None = None
    technologist_id: str | None = None
    equipment: str | None = Field(default=None, max_length=80)


class CompleteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    images_count: int | None = Field(default=None, ge=1, le=100000)
    dose_dlp: Decimal | None = Field(default=None, ge=0)
    contrast_used: bool = False
    contrast_agent: str | None = Field(default=None, max_length=80)
    notes: str | None = Field(default=None, max_length=2000)


class CancelRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(min_length=5, max_length=500)


class ArriveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    notes: str | None = Field(default=None, max_length=2000)


class ReportDraftRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    technique: str | None = Field(default=None, max_length=2000)
    findings: str = Field(min_length=3, max_length=20000)
    impression: str = Field(min_length=3, max_length=5000)
    recommendation: str | None = Field(default=None, max_length=5000)
    comparison: str | None = Field(default=None, max_length=2000)
    critical_finding: bool = False
    appointments: list[dict[str, Any]] | None = None
    drugs: list[dict[str, Any]] | None = None


class AddendumRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    addendum: str = Field(min_length=3, max_length=5000)


class CriticalNotifyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    notified_to: str = Field(min_length=2, max_length=160)
    note: str | None = Field(default=None, max_length=2000)


class OrthancStudyOut(BaseModel):
    orthanc_id: str
    study_instance_uid: str
    patient_name: str
    patient_id: str
    birth_date: str | None
    study_date: str | None
    study_time: str | None
    description: str
    accession_number: str
    modalities: list[str]
    series_count: int
    instances_count: int
    request_id: str | None = None
    open_care_study_id: str | None = None


class OrthancImportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    orthanc_study_id: str = Field(min_length=1, max_length=64)
    patient_id: str = Field(min_length=1, max_length=26)
    exam_id: str = Field(min_length=1, max_length=26)


class TemplateCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=3, max_length=120)
    modality: str | None = Field(default=None, pattern="^(RX|CT|MR|US|MAMMO|OTHER)$")
    exam_id: str | None = None
    technique: str | None = Field(default=None, max_length=4000)
    findings: str | None = Field(default=None, max_length=20000)
    impression: str | None = Field(default=None, max_length=5000)
    recommendation: str | None = Field(default=None, max_length=5000)
    active: bool = True


class TemplateUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=3, max_length=120)
    modality: str | None = Field(default=None, pattern="^(RX|CT|MR|US|MAMMO|OTHER)$")
    exam_id: str | None = None
    technique: str | None = Field(default=None, max_length=4000)
    findings: str | None = Field(default=None, max_length=20000)
    impression: str | None = Field(default=None, max_length=5000)
    recommendation: str | None = Field(default=None, max_length=5000)
    active: bool | None = None


class TemplateOut(BaseModel):
    id: str
    name: str
    modality: str | None
    exam_id: str | None
    exam_name: str | None = None
    technique: str | None
    findings: str | None
    impression: str | None
    recommendation: str | None
    active: bool


class PreviousReportOut(BaseModel):
    report_id: str
    study_id: str
    request_id: str
    exam_name: str
    modality: str
    performed_at: UtcDatetime
    signed_at: UtcDatetime | None
    radiologist_name: str | None = None
    technique: str | None
    findings: str | None
    impression: str | None
    recommendation: str | None
    comparison: str | None


class StudyOut(BaseModel):
    id: str
    request_id: str
    accession_number: str
    modality: str
    body_part: str
    performed_at: UtcDatetime
    technologist_id: str | None
    technologist_name: str | None
    room_id: str | None
    room_name: str | None
    equipment: str | None
    contrast_used: bool
    contrast_agent: str | None
    images_count: int | None
    dose_dlp: float | None
    status: str
    notes: str | None
    orthanc_study_id: str | None = None
    assigned_radiologist_id: str | None = None
    assigned_radiologist_name: str | None = None


class ReportOut(BaseModel):
    id: str
    study_id: str
    radiologist_id: str
    radiologist_name: str | None
    technique: str | None
    findings: str | None
    impression: str | None
    recommendation: str | None
    comparison: str | None
    critical_finding: bool
    critical_notified_at: UtcDatetime | None
    critical_notified_to: str | None
    addendum: str | None
    status: str
    signed_at: UtcDatetime | None
    appointments: list[dict[str, Any]] = Field(default_factory=list)
    drugs: list[dict[str, Any]] = Field(default_factory=list)


class RequestDetailOut(BaseModel):
    request: RequestOut
    study: StudyOut | None
    report: ReportOut | None
    patient: dict[str, Any]
    history: list[RequestOut]


class WorklistOut(BaseModel):
    date: str
    generated_at: UtcDatetime
    rows: list[RequestOut]
    counts_by_status: dict[str, int]
    counts_by_priority: dict[str, int]


class StatsOut(BaseModel):
    from_: UtcDatetime = Field(alias="from")
    to: UtcDatetime
    requested: int
    completed: int
    reported: int
    cancelled: int
    open_requests: int
    awaiting_report: int
    critical_pending: int
    average_turnaround_minutes: float | None
    by_modality: list[dict[str, Any]]
    by_priority: list[dict[str, Any]]

    model_config = ConfigDict(populate_by_name=True)
