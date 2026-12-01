# SPDX-License-Identifier: AGPL-3.0-or-later
"""Schemi materno-infantili e vaccinali."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from opencare.schemas.common import UtcDatetime


class PregnancyCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    patient_id: str
    lmp: date | None = None
    edd: date | None = None
    gravida: int = Field(default=1, ge=1, le=30)
    para: int = Field(default=0, ge=0, le=30)
    risk_level: str = Field(default="LOW", pattern="^(LOW|MEDIUM|HIGH)$")
    notes: str | None = Field(default=None, max_length=4000)


class PregnancyDetailOut(BaseModel):
    pregnancy: dict[str, Any]
    patient: dict[str, Any]
    visits: list[dict[str, Any]]
    delivery: dict[str, Any] | None


class PrenatalVisitCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    visited_at: datetime | None = None
    weight_kg: float | None = Field(default=None, ge=20, le=300)
    pa_systolic: int | None = Field(default=None, ge=40, le=300)
    pa_diastolic: int | None = Field(default=None, ge=20, le=200)
    gestational_week: int | None = Field(default=None, ge=0, le=45)
    findings: str | None = Field(default=None, max_length=8000)
    clinician_id: str | None = None
    encounter_id: str | None = None
    risk_level: str | None = Field(default=None, pattern="^(LOW|MEDIUM|HIGH)$")


class NewbornCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    patient_id: str | None = None
    first_name: str | None = Field(default=None, max_length=120)
    last_name: str | None = Field(default=None, max_length=120)
    sex: str | None = Field(default=None, pattern="^[MFXU]$")
    apgar_1: int | None = Field(default=None, ge=0, le=10)
    apgar_5: int | None = Field(default=None, ge=0, le=10)
    weight_g: int | None = Field(default=None, ge=200, le=8000)
    length_cm: float | None = Field(default=None, ge=20, le=80)
    outcome: str = Field(default="ALIVE", pattern="^(ALIVE|STILLBIRTH|DECEASED)$")


class DeliveryCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    started_at: datetime | None = None
    delivered_at: datetime | None = None
    mode: str = Field(pattern="^(VAGINAL|OPERATIVE|CESAREAN|OTHER)$")
    gestational_week: int | None = Field(default=None, ge=0, le=45)
    complications: str | None = Field(default=None, max_length=8000)
    midwife_id: str | None = None
    clinician_id: str | None = None
    admission_id: str | None = None
    newborns: list[NewbornCreateRequest] = Field(default_factory=list, max_length=6)


class DeliveryDetailOut(BaseModel):
    delivery: dict[str, Any]
    patient: dict[str, Any]
    newborns: list[dict[str, Any]]


class VaccineCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=2, max_length=24)
    name_key: str | None = Field(default=None, max_length=160)
    doses_required: int = Field(default=1, ge=1, le=20)
    interval_days: int | None = Field(default=None, ge=0, le=3650)
    active: bool = True


class VaccineOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    code: str
    name_key: str
    doses_required: int
    interval_days: int | None
    active: bool


class VaccinationCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    patient_id: str
    vaccine_id: str
    dose_number: int = Field(default=1, ge=1, le=20)
    administered_on: date | None = None
    lot_number: str | None = Field(default=None, max_length=48)
    site: str | None = Field(default=None, max_length=48)
    administered_by: str | None = None
    encounter_id: str | None = None
    notes: str | None = Field(default=None, max_length=4000)


class VaccinationOut(BaseModel):
    id: str
    patient_id: str
    dose_number: int
    administered_on: date
    lot_number: str | None
    site: str | None
    administered_by: str
    notes_enc: str | None = None
    vaccine_id: str
    vaccine_code: str
    name_key: str


class DueVaccinationOut(BaseModel):
    patient_id: str
    chart_number: str | None
    last_name: str | None
    first_name: str | None
    vaccine_id: str
    vaccine_code: str
    name_key: str
    last_dose: int
    next_dose: int
    due_on: date
    overdue: bool


class CertificateOut(BaseModel):
    certificate_id: str
    issued_at: UtcDatetime
