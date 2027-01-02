# SPDX-License-Identifier: AGPL-3.0-or-later
"""Schemi del blocco operatorio."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field


class SessionCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_date: date | None = None
    room_id: str | None = None
    start_at: datetime | None = None
    end_at: datetime | None = None
    notes: str | None = Field(default=None, max_length=4000)


class SessionOut(BaseModel):
    id: str
    room_id: str | None = None
    room_name: str | None = None
    session_date: date
    start_at: datetime | None = None
    end_at: datetime | None = None
    status: str
    notes: str | None = None
    created_at: datetime
    procedure_count: int | None = None
    planned_count: int | None = None
    completed_count: int | None = None
    procedures: list[ProcedureOut] | None = None


class ProcedureCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    patient_id: str
    admission_id: str | None = None
    procedure_code: str | None = Field(default=None, max_length=16)
    procedure_name: str = Field(min_length=2, max_length=400)
    urgency: str = Field(default="ELECTIVE", pattern="^(ELECTIVE|URGENT|EMERGENCY)$")
    scheduled_at: datetime | None = None
    surgeon_id: str | None = None
    anesthetist_id: str | None = None
    anesthesia_type: str = Field(
        default="NONE", pattern="^(NONE|LOCAL|SEDATION|SPINAL|GENERAL|OTHER)$"
    )
    asa_class: int | None = Field(default=None, ge=1, le=5)


class ProcedureRecordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    anesthesia_type: str | None = Field(
        default=None, pattern="^(NONE|LOCAL|SEDATION|SPINAL|GENERAL|OTHER)$"
    )
    asa_class: int | None = Field(default=None, ge=1, le=5)
    anesthesia_notes: str | None = Field(default=None, max_length=8000)
    report: str | None = Field(default=None, max_length=12000)
    specimens_count: int | None = Field(default=None, ge=0, le=500)
    blood_loss_ml: int | None = Field(default=None, ge=0, le=20000)
    premedication: str | None = Field(default=None, max_length=4000)
    induction: str | None = Field(default=None, max_length=4000)
    maintenance: str | None = Field(default=None, max_length=4000)
    emergence: str | None = Field(default=None, max_length=4000)
    airway: str | None = Field(default=None, max_length=1000)
    monitoring: str | None = Field(default=None, max_length=2000)
    findings: str | None = Field(default=None, max_length=8000)
    closure: str | None = Field(default=None, max_length=4000)
    team: str | None = Field(default=None, max_length=2000)


class ChecklistRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    phase: str = Field(pattern="^(SIGN_IN|TIME_OUT|SIGN_OUT)$")
    confirmed: bool = True


class CancelRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(min_length=4, max_length=2000)


class ProcedureOut(BaseModel):
    id: str
    session_id: str
    patient_id: str
    chart_number: str | None = None
    last_name: str | None = None
    first_name: str | None = None
    birth_date: date | None = None
    admission_id: str | None = None
    procedure_code: str | None = None
    procedure_name: str
    urgency: str
    status: str
    scheduled_at: datetime | None = None
    started_at: datetime | None = None
    ended_at: datetime | None = None
    surgeon_id: str | None = None
    anesthetist_id: str | None = None
    anesthesia_type: str
    asa_class: int | None = None
    sign_in_at: datetime | None = None
    time_out_at: datetime | None = None
    sign_out_at: datetime | None = None
    anesthesia_notes: str | None = None
    report: str | None = None
    specimens_count: int | None = None
    blood_loss_ml: int | None = None
    premedication: str | None = None
    induction: str | None = None
    maintenance: str | None = None
    emergence: str | None = None
    airway: str | None = None
    monitoring: str | None = None
    findings: str | None = None
    closure: str | None = None
    team: str | None = None
    cancel_reason: str | None = None
    created_at: datetime


SessionOut.model_rebuild()
