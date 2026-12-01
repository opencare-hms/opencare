# SPDX-License-Identifier: AGPL-3.0-or-later
"""Schemi dello stato generale del paziente."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict, Field

from opencare.schemas.common import UtcDatetime


class AlertOut(BaseModel):
    kind: str
    severity: str
    description: str
    active_from: UtcDatetime


class StatusView(BaseModel):
    patient_id: str
    chart_number: str
    last_name: str | None = None
    first_name: str | None = None
    sex: str | None = None
    birth_date: date | None = None
    identity_confirmed: bool = True
    location_type: str
    clinical_condition: str
    encounter_id: str | None = None
    er_access_id: str | None = None
    department_id: str | None = None
    department_code: str | None = None
    department_name: str | None = None
    room_code: str | None = None
    bed_code: str | None = None
    since: UtcDatetime | None = None
    alerts: list[AlertOut] = Field(default_factory=list)


class DepartmentCount(BaseModel):
    department_id: str
    department_name: str | None = None
    count: int


class BoardOut(BaseModel):
    patients: list[StatusView]
    by_location: dict[str, int]
    by_department: list[DepartmentCount]


class LocateOut(BaseModel):
    query: str
    matches: list[StatusView]


class StatusEventOut(BaseModel):
    id: str
    patient_id: str
    chart_number: str
    location_type: str
    department_id: str | None
    bed_id: str | None
    clinical_condition: str
    source_event: str
    from_at: UtcDatetime
    to_at: UtcDatetime | None


class HistoryItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    location_type: str
    department_id: str | None
    bed_id: str | None
    clinical_condition: str
    source_event: str
    from_at: UtcDatetime
    to_at: UtcDatetime | None


class CurrentStatusOut(BaseModel):
    location_type: str
    clinical_condition: str
    department_id: str | None
    updated_at: UtcDatetime


class StatusHistoryOut(BaseModel):
    patient_id: str
    chart_number: str
    current: CurrentStatusOut | None
    alerts: list[AlertOut]
    history: list[HistoryItemOut]




__all__ = [
    "AlertOut",
    "BoardOut",
    "HistoryItemOut",
    "LocateOut",
    "StatusEventOut",
    "StatusHistoryOut",
    "StatusView",
]
