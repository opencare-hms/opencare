# SPDX-License-Identifier: AGPL-3.0-or-later
"""Schemi HTTP della degenza: consulenze, terapia, bilancio, score, social, blocco operatorio."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ConsultationRequest(_Strict):
    specialty: str = Field(min_length=2, max_length=80)
    reason: str = Field(min_length=3, max_length=2000)
    notes: str | None = Field(default=None, max_length=4000)


class ConsultationRespondRequest(_Strict):
    response: str = Field(min_length=3, max_length=8000)


class ConsultationOut(BaseModel):
    id: str
    admission_id: str
    specialty: str
    reason: str
    status: str
    request_notes: str | None = None
    response: str | None = None
    requested_by: str
    requested_at: datetime
    responded_by: str | None = None
    responded_at: datetime | None = None


class TherapyPrescriptionRequest(_Strict):
    drug_name: str = Field(min_length=2, max_length=160)
    dose: str = Field(min_length=1, max_length=80)
    route: str = Field(min_length=1, max_length=40)
    frequency: str | None = Field(default=None, max_length=80)
    schedule_times: list[str] | str | None = None
    start_at: datetime | None = None
    end_at: datetime | None = None
    notes: str | None = Field(default=None, max_length=4000)


class TherapyPrescriptionOut(BaseModel):
    id: str
    admission_id: str
    drug_name: str
    dose: str
    route: str
    frequency: str | None = None
    schedule_times: list[str]
    start_at: datetime
    end_at: datetime | None = None
    active: bool
    notes: str | None = None
    prescribed_by: str


class TherapyAdministerRequest(_Strict):
    scheduled_for: datetime | None = None
    status: str = "GIVEN"
    notes: str | None = Field(default=None, max_length=2000)


class TherapyAdministrationOut(BaseModel):
    id: str
    prescription_id: str
    admission_id: str
    scheduled_for: datetime
    status: str
    administered_at: datetime | None = None
    administered_by: str
    notes: str | None = None


class TherapyScheduleSlotOut(BaseModel):
    prescription_id: str
    drug_name: str
    dose: str
    route: str
    time: str
    scheduled_for: datetime
    administration_id: str | None = None
    status: str


class TherapyTimesRequest(_Strict):
    times: list[str]


class TherapyTimesOut(BaseModel):
    times: list[str]


class FluidBalanceRequest(_Strict):
    recorded_at: datetime | None = None
    intake_oral_ml: int = Field(default=0, ge=0, le=100000)
    intake_iv_ml: int = Field(default=0, ge=0, le=100000)
    intake_other_ml: int = Field(default=0, ge=0, le=100000)
    output_urine_ml: int = Field(default=0, ge=0, le=100000)
    output_drain_ml: int = Field(default=0, ge=0, le=100000)
    output_other_ml: int = Field(default=0, ge=0, le=100000)
    notes: str | None = Field(default=None, max_length=4000)


class FluidBalanceOut(BaseModel):
    id: str
    admission_id: str
    recorded_at: datetime
    intake_oral_ml: int
    intake_iv_ml: int
    intake_other_ml: int
    output_urine_ml: int
    output_drain_ml: int
    output_other_ml: int
    notes: str | None = None
    recorded_by: str


class FluidTotalsOut(BaseModel):
    intake_ml: int
    output_ml: int
    balance_ml: int


class FluidDailyOut(FluidTotalsOut):
    day: str


class FluidBalancePageOut(BaseModel):
    entries: list[FluidBalanceOut]
    totals: FluidTotalsOut
    daily: list[FluidDailyOut]


class ScoreRequest(_Strict):
    kind: str = "SOFA"
    inputs: dict[str, Any]
    recorded_at: datetime | None = None


class ScoreOut(BaseModel):
    id: str
    admission_id: str
    kind: str
    total: int
    inputs: dict[str, Any]
    components: dict[str, Any]
    recorded_at: datetime
    recorded_by: str


class QualityCheckOut(BaseModel):
    code: str
    label: str
    category: str
    ok: bool
    detail: str = ""


class QualityOut(BaseModel):
    admission_id: str
    state: str
    checks: list[QualityCheckOut]
    summary: dict[str, int]


class DischargeSuggestionsOut(BaseModel):
    discharge_diagnosis: str | None = None
    icd10_discharge: str | None = None
    notes: str = ""
    source: dict[str, int]


class IcuLatestObservationOut(BaseModel):
    measured_at: datetime
    news2_score: int | None = None
    is_abnormal: bool = False
    values: dict[str, Any] = Field(default_factory=dict)


class IcuLatestScoreOut(BaseModel):
    kind: str
    total: int
    recorded_at: datetime


class IcuPatientOut(BaseModel):
    admission_id: str
    encounter_id: str
    patient_id: str
    chart_number: str
    patient_name: str
    department_id: str
    department_name: str
    room_code: str | None = None
    bed_code: str | None = None
    admitted_at: datetime
    latest_observation: IcuLatestObservationOut | None = None
    latest_score: IcuLatestScoreOut | None = None
    fluid_today: FluidTotalsOut


class ChatPostRequest(_Strict):
    body: str = Field(min_length=1, max_length=4000)
    department_id: str | None = Field(default=None, max_length=26)


class ChatMessageOut(BaseModel):
    id: str
    department_id: str | None = None
    author_id: str
    author_name: str | None = None
    body: str
    created_at: datetime


class BulletinPostRequest(_Strict):
    title: str = Field(min_length=2, max_length=200)
    body: str = Field(min_length=2, max_length=8000)
    pinned: bool = False


class BulletinPostOut(BaseModel):
    id: str
    author_id: str
    author_name: str | None = None
    title: str
    body: str
    pinned: bool
    created_at: datetime


class DashboardWidgetsRequest(_Strict):
    widgets: list[str] = Field(min_length=1, max_length=30)


class DashboardWidgetsOut(BaseModel):
    widgets: list[str]


class PatientQrOut(BaseModel):
    patient_id: str
    chart_number: str
    full_name: str
    birth_date: date
    payload: str
    svg: str


# -- blocco operatorio esteso ------------------------------------------------
class SurgeryObservationRequest(_Strict):
    values: dict[str, Any]
    measured_at: datetime | None = None


class SurgeryObservationOut(BaseModel):
    id: str
    procedure_id: str
    measured_at: datetime
    news2_score: int | None = None
    values: dict[str, Any]


class SurgeryMedicationRequest(_Strict):
    drug_name: str = Field(min_length=2, max_length=160)
    dose: str = Field(min_length=1, max_length=80)
    route: str = Field(min_length=1, max_length=40)
    administered_at: datetime | None = None


class SurgeryMedicationOut(BaseModel):
    id: str
    procedure_id: str
    drug_name: str
    dose: str
    route: str
    administered_at: datetime


class SurgeryFluidRequest(_Strict):
    intake_ml: int = Field(default=0, ge=0, le=100000)
    output_ml: int = Field(default=0, ge=0, le=100000)
    recorded_at: datetime | None = None
    notes: str | None = Field(default=None, max_length=2000)


class SurgeryFluidOut(BaseModel):
    id: str
    procedure_id: str
    recorded_at: datetime
    intake_ml: int
    output_ml: int
    notes: str | None = None


class SurgeryFluidsPageOut(BaseModel):
    entries: list[SurgeryFluidOut]
    totals: FluidTotalsOut


class SurgeryMaterialRequest(_Strict):
    item_id: str = Field(min_length=1, max_length=26)
    quantity: int = Field(ge=1, le=10000)
    notes: str | None = Field(default=None, max_length=2000)


class SurgeryMaterialOut(BaseModel):
    id: str
    item_id: str
    item_name: str
    item_code: str | None = None
    quantity: int
    movement_id: str | None = None
    notes: str | None = None
    created_at: datetime


class SurgeryItemCountRequest(_Strict):
    kind: str
    item_name: str = Field(min_length=2, max_length=120)
    initial_count: int = Field(ge=0, le=10000)
    final_count: int = Field(ge=0, le=10000)
    notes: str | None = Field(default=None, max_length=2000)


class SurgeryItemCountOut(BaseModel):
    id: str
    procedure_id: str
    kind: str
    item_name: str
    initial_count: int
    final_count: int
    correct: bool
    notes: str | None = None
    recorded_by: str
    created_at: datetime
