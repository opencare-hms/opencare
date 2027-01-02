# SPDX-License-Identifier: AGPL-3.0-or-later
"""Schemi degli screening oncologici."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ScreeningProgramCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=2, max_length=24)
    name: str = Field(min_length=2, max_length=160)
    kind: str = Field(pattern="^(CERVICAL|MAMMOGRAPHY|COLORECTAL|CARDIOVASCULAR|OTHER)$")
    target_sex: str | None = Field(default=None, pattern="^[MFmf]$")
    age_min: int | None = Field(default=None, ge=0, le=120)
    age_max: int | None = Field(default=None, ge=1, le=120)
    interval_months: int = Field(default=24, ge=1, le=120)
    active: bool = True


class ScreeningProgramOut(BaseModel):
    id: str
    code: str
    name: str
    kind: str
    target_sex: str | None = None
    age_min: int | None = None
    age_max: int | None = None
    interval_months: int
    active: bool
    created_at: datetime
    target_population: int | None = None


class GenerateInvitationsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    max_new: int = Field(default=100, ge=1, le=1000)


class GenerateInvitationsOut(BaseModel):
    program_id: str
    created: int
    skipped_excluded: int


class InvitationBookRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    appointment_at: datetime


class InvitationOutcomeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    outcome: str = Field(pattern="^(NEGATIVE|POSITIVE|INADEQUATE|REFUSED|NO_SHOW)$")
    performed_on: date | None = None
    notes: str | None = Field(default=None, max_length=4000)


class SecondLevelRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    outcome: str = Field(pattern="^(NEGATIVE|BENIGN|MALIGNANT|INADEQUATE|OTHER)$")
    on: date | None = None


class InvitationOut(BaseModel):
    id: str
    program_id: str
    patient_id: str
    chart_number: str | None = None
    last_name: str | None = None
    first_name: str | None = None
    birth_date: date | None = None
    sex: str | None = None
    invitation_type: str
    status: str
    scheduled_on: date
    sent_on: date | None = None
    last_reminder_on: date | None = None
    remind_count: int
    appointment_at: datetime | None = None
    performed_on: date | None = None
    outcome: str | None = None
    second_level_required: bool
    second_level_on: date | None = None
    second_level_outcome: str | None = None
    notes: str | None = None
    closed_at: datetime | None = None
    program_code: str | None = None
    program_name: str | None = None


class ExclusionCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    program_id: str
    patient_id: str
    kind: str = Field(default="TEMPORARY", pattern="^(TEMPORARY|PERMANENT)$")
    reason: str | None = Field(default=None, max_length=2000)
    starts_on: date | None = None
    ends_on: date | None = None


class ExclusionOut(BaseModel):
    id: str
    program_id: str
    patient_id: str
    chart_number: str | None = None
    last_name: str | None = None
    first_name: str | None = None
    kind: str
    reason: str | None = None
    starts_on: date
    ends_on: date | None = None
    active: bool
    created_at: datetime


class IndicatorsOut(BaseModel):
    program_id: str
    program_code: str
    program_name: str
    target_population: int
    invitations_total: int
    invitations_sent: int
    invitations_planned: int
    performed: int
    refused: int
    no_show: int
    negative: int
    positive: int
    inadequate: int
    second_level_required: int
    second_level_done: int
    extension_percent: float
    adherence_percent: float


class AnyOut(BaseModel):
    data: dict[str, Any]
