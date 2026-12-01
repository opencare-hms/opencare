# SPDX-License-Identifier: AGPL-3.0-or-later
"""Schemi dell'ambulatorio e dell'agenda."""

from __future__ import annotations

from datetime import date, datetime, time
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from opencare.schemas.common import UtcDatetime


class ClinicCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=2, max_length=32)
    name_key: str | None = Field(default=None, max_length=160)
    department_id: str | None = None
    specialty: str | None = Field(default=None, max_length=80)
    slot_minutes: int = Field(default=20, ge=5, le=240)
    active: bool = True


class ClinicOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    department_id: str | None
    code: str
    name_key: str
    specialty: str | None
    slot_minutes: int
    active: bool


class SlotGenerateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    clinic_id: str
    clinician_id: str | None = None
    date: date
    start_time: time
    end_time: time


class SlotOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    clinic_id: str
    clinician_id: str | None
    starts_at: UtcDatetime
    ends_at: UtcDatetime
    status: str


class SlotUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: str = Field(pattern="^(FREE|BLOCKED|CANCELLED)$")
    reason: str | None = Field(default=None, max_length=300)


class AgendaItemOut(BaseModel):
    slot_id: str
    clinic_id: str
    clinic_code: str
    clinic_name_key: str
    clinician_id: str | None
    starts_at: UtcDatetime
    ends_at: UtcDatetime
    slot_status: str
    appointment_id: str | None = None
    appointment_status: str | None = None
    patient_id: str | None = None
    chart_number: str | None = None
    last_name: str | None = None
    first_name: str | None = None


class AppointmentCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    slot_id: str
    patient_id: str
    reason: str | None = Field(default=None, max_length=1000)
    from_er: bool = False


class AppointmentUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    slot_id: str | None = None
    reason: str | None = Field(default=None, max_length=300)


class AppointmentOut(BaseModel):
    id: str
    slot_id: str
    patient_id: str
    clinic_id: str
    clinic_code: str | None = None
    clinician_id: str | None = None
    status: str
    reason: str | None = None
    from_er: bool
    encounter_id: str | None = None
    follow_up_of_visit_id: str | None = None
    cancellation_reason: str | None = None
    starts_at: UtcDatetime | None = None
    ends_at: UtcDatetime | None = None
    chart_number: str | None = None
    last_name: str | None = None
    first_name: str | None = None
    ticket: dict[str, Any] | None = None


class QueueItemOut(BaseModel):
    id: str
    clinic_id: str
    clinic_code: str
    patient_id: str
    appointment_id: str | None = None
    number: int
    status: str
    issued_at: UtcDatetime
    called_at: UtcDatetime | None = None
    chart_number: str
    last_name: str
    first_name: str
    appointment_status: str | None = None


class VisitCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    appointment_id: str | None = None
    patient_id: str | None = None
    clinic_id: str | None = None
    clinician_id: str | None = None
    anamnesis: str | None = Field(default=None, max_length=8000)
    objective_exam: str | None = Field(default=None, max_length=8000)


class VisitCloseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    diagnosis: str = Field(min_length=3, max_length=4000)
    therapy: str | None = Field(default=None, max_length=8000)
    follow_up: str | None = Field(default=None, max_length=4000)
    anamnesis: str | None = Field(default=None, max_length=8000)
    objective_exam: str | None = Field(default=None, max_length=8000)


class VisitOut(BaseModel):
    id: str
    encounter_id: str
    appointment_id: str | None = None
    clinic_id: str
    clinic_code: str | None = None
    patient_id: str | None = None
    chart_number: str | None = None
    last_name: str | None = None
    first_name: str | None = None
    anamnesis: str | None = None
    objective_exam: str | None = None
    diagnosis: str | None = None
    therapy: str | None = None
    follow_up: str | None = None
    started_at: UtcDatetime
    ended_at: UtcDatetime | None = None
    clinician_id: str | None = None


class PrescriptionCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: str = Field(pattern="^(DRUG|EXAM|REFERRAL|CERTIFICATE)$")
    payload: dict[str, Any]
    document_id: str | None = None


class PrescriptionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    opd_visit_id: str
    kind: str
    payload: dict[str, Any]
    status: str
    issued_at: UtcDatetime
    issued_by: str
    document_id: str | None = None


class FollowUpCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    starts_at: datetime
    reason: str | None = Field(default=None, max_length=300)


class FollowUpOut(BaseModel):
    id: str
    slot_id: str
    patient_id: str
    clinic_id: str
    status: str
    starts_at: UtcDatetime | None = None
    follow_up_of_visit_id: str | None = None
