# SPDX-License-Identifier: AGPL-3.0-or-later
"""Schemi del laboratorio e della diagnostica per immagini."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from opencare.schemas.common import UtcDatetime


class LabTestCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=2, max_length=32)
    name_key: str | None = Field(default=None, max_length=160)
    specimen: str | None = Field(default=None, max_length=48)
    unit: str | None = Field(default=None, max_length=24)
    result_type: str = Field(default="NUMERIC", pattern="^(NUMERIC|TEXT|BOOLEAN)$")
    active: bool = True


class LabTestUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name_key: str | None = Field(default=None, max_length=160)
    specimen: str | None = Field(default=None, max_length=48)
    unit: str | None = Field(default=None, max_length=24)
    result_type: str | None = Field(default=None, pattern="^(NUMERIC|TEXT|BOOLEAN)$")
    active: bool | None = None


class LabTestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    code: str
    name_key: str
    specimen: str | None
    unit: str | None
    result_type: str
    active: bool


class RangeCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sex: str | None = Field(default=None, pattern="^[MFXU]$")
    age_min: int | None = Field(default=None, ge=0, le=130)
    age_max: int | None = Field(default=None, ge=0, le=130)
    low: float | None = None
    high: float | None = None
    critical_low: float | None = None
    critical_high: float | None = None
    unit: str | None = Field(default=None, max_length=24)


class RangeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    lab_test_id: str
    sex: str | None
    age_min: int | None
    age_max: int | None
    low: float | None
    high: float | None
    critical_low: float | None
    critical_high: float | None
    unit: str | None


class RequestCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    encounter_id: str | None = None
    er_access_id: str | None = None
    kind: str = Field(default="LAB", pattern="^(LAB|IMAGING|CONSULTATION|PROCEDURE)$")
    priority: str = Field(default="ROUTINE", pattern="^(ROUTINE|URGENT|STAT)$")
    lab_test_ids: list[str] = Field(default_factory=list, max_length=50)
    clinical_question: str | None = Field(default=None, max_length=2000)
    triage_priority: int | None = Field(default=None, ge=1, le=5)


class CollectRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    barcode: str | None = Field(default=None, max_length=48)
    notes: str | None = Field(default=None, max_length=500)


class ResultEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    item_id: str
    value_numeric: float | None = None
    value_text: str | None = Field(default=None, max_length=500)


class ResultsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    results: list[ResultEntry] = Field(min_length=1, max_length=50)


class CancelRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(min_length=10, max_length=1000)


class WorklistItemOut(BaseModel):
    id: str
    encounter_id: str | None = None
    kind: str
    priority: str
    status: str
    requested_at: UtcDatetime
    triage_priority: int | None = None
    patient_id: str | None = None
    chart_number: str | None = None
    last_name: str | None = None
    first_name: str | None = None
    items_count: int


class RequestOut(BaseModel):
    request: dict[str, Any]
    patient: dict[str, Any]
    items: list[dict[str, Any]]


class SeriesPointOut(BaseModel):
    resulted_at: UtcDatetime
    value_numeric: float | None = None
    value_text: str | None = None
    unit: str | None = None
    flag: str
    test_code: str
    name_key: str


class ImagingStudyCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    encounter_id: str
    modality: str = Field(pattern="^(RX|CT|MR|US|MAMMO|OTHER)$")
    body_part: str = Field(min_length=2, max_length=120)
    performed_at: datetime | None = None
    technician_id: str | None = None
    report_id: str | None = None


class ImagingStudyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    encounter_id: str
    modality: str
    body_part: str
    performed_at: UtcDatetime
    technician_id: str | None
    report_id: str | None


class AttachmentCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content_base64: str = Field(min_length=16)
    filename: str | None = Field(default=None, max_length=120)


class AttachmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    study_id: str
    storage_path: str
    sha256: str
    media_type: str
    created_at: UtcDatetime


class StudyDetailOut(BaseModel):
    study: dict[str, Any]
    patient: dict[str, Any]
    attachments: list[dict[str, Any]]
