# SPDX-License-Identifier: AGPL-3.0-or-later
"""Schemi HTTP ADT (docs/04-api.md §4)."""

from __future__ import annotations

import json
from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from opencare.db.models import (
    Admission,
    Bed,
    ClinicalNote,
    Diagnosis,
    DischargeType,
    Encounter,
    Intervention,
    NursingHandover,
    Observation,
    Patient,
    Transfer,
)
from opencare.services.adt import AdmissionDetail, BedView, DepartmentBoard


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


# -- mappa letti ----------------------------------------------------------
class BedOccupancyOut(BaseModel):
    admission_id: str
    patient_id: str
    chart_number: str
    full_name: str
    sex: str
    admitted_at: datetime
    responsible_doctor_id: str | None = None


class BedOut(BaseModel):
    id: str
    code: str
    status: str
    isolation_capable: bool
    block_reason: str | None = None
    occupancy: BedOccupancyOut | None = None


class RoomOut(BaseModel):
    id: str
    code: str
    name: str
    beds: list[BedOut]


class DepartmentBoardOut(BaseModel):
    id: str
    code: str
    name: str
    kind: str
    total_beds: int
    occupied_beds: int
    available_beds: int
    blocked_beds: int
    rooms: list[RoomOut]


class BedHistoryOut(BaseModel):
    id: str
    admission_id: str
    from_at: datetime
    to_at: datetime | None = None
    patient_id: str
    chart_number: str
    full_name: str


class BedBlockRequest(_Strict):
    reason: str = Field(min_length=5, max_length=300)


class BedOut2(BaseModel):
    """Risposta sintetica di blocco/sblocco."""

    id: str
    code: str
    status: str
    block_reason: str | None = None


# -- ricoveri -------------------------------------------------------------
class TransferOut(BaseModel):
    id: str
    from_department_id: str | None = None
    to_department_id: str
    from_bed_id: str | None = None
    to_bed_id: str | None = None
    occurred_at: datetime
    reason: str


class DiagnosisOut(BaseModel):
    id: str
    coding_system: str
    code: str
    description: str | None = None
    kind: str
    diagnosed_at: datetime


class InterventionOut(BaseModel):
    id: str
    code: str
    name: str
    started_at: datetime
    ended_at: datetime | None = None
    outcome: str | None = None
    surgeon_id: str | None = None
    theatre_room_id: str | None = None


class AdmissionSummaryOut(BaseModel):
    id: str
    encounter_id: str
    state: str
    admission_type: str
    admission_source: str
    patient_id: str
    chart_number: str
    patient_name: str
    sex: str
    birth_date: date
    department_id: str | None = None
    department_name: str | None = None
    room_id: str | None = None
    bed_id: str | None = None
    bed_code: str | None = None
    admitted_at: datetime
    discharged_at: datetime | None = None
    los_days: int | None = None
    sdo_status: str
    sdo_ready: bool
    responsible_doctor_id: str | None = None


class AdmissionDetailOut(AdmissionSummaryOut):
    admitting_diagnosis: str | None = None
    icd10_admitting: str | None = None
    discharge_outcome: str | None = None
    discharge_type_id: str | None = None
    discharge_diagnosis: str | None = None
    icd10_discharge: str | None = None
    discharge_notes: str | None = None
    discharge_cancelled_at: datetime | None = None
    discharge_cancel_reason: str | None = None
    transfers: list[TransferOut]
    diagnoses: list[DiagnosisOut]
    interventions: list[InterventionOut]


class AdmissionCreateRequest(_Strict):
    patient_id: str = Field(min_length=1, max_length=26)
    department_id: str = Field(min_length=1, max_length=26)
    admission_type: str = "ORDINARY"
    admission_source: str | None = None
    er_access_id: str | None = Field(default=None, max_length=26)
    responsible_doctor_id: str | None = Field(default=None, max_length=26)
    bed_id: str | None = Field(default=None, max_length=26)
    admitting_diagnosis: str | None = Field(default=None, max_length=2000)
    icd10_admitting: str | None = Field(default=None, max_length=16)


class TransferRequest(_Strict):
    to_department_id: str = Field(min_length=1, max_length=26)
    to_bed_id: str | None = Field(default=None, max_length=26)
    reason: str = Field(min_length=10, max_length=1000)


class DischargeRequest(_Strict):
    discharge_outcome: str = "HOME"
    discharge_type_id: str | None = Field(default=None, max_length=26)
    discharge_diagnosis: str | None = Field(default=None, max_length=2000)
    icd10_discharge: str | None = Field(default=None, max_length=16)
    notes: str | None = Field(default=None, max_length=4000)


class CancelDischargeRequest(_Strict):
    reason: str = Field(min_length=10, max_length=300)


class DiagnosisCreateRequest(_Strict):
    coding_system: str = "ICD10"
    code: str = Field(min_length=1, max_length=16)
    description: str | None = Field(default=None, max_length=1000)
    kind: str = "PRIMARY"


class InterventionCreateRequest(_Strict):
    code: str | None = Field(default=None, max_length=16)
    name: str = Field(min_length=2, max_length=300)
    surgeon_id: str | None = Field(default=None, max_length=26)
    theatre_room_id: str | None = Field(default=None, max_length=26)
    outcome: str | None = None
    notes: str | None = Field(default=None, max_length=2000)


class NoteCreateRequest(_Strict):
    note_type: str = "PROGRESS"
    body: str = Field(min_length=3, max_length=8000)
    corrects_note_id: str | None = Field(default=None, max_length=26)


class NoteOut(BaseModel):
    id: str
    note_type: str
    body: str
    corrects_note_id: str | None = None
    recorded_at: datetime
    author_id: str
    author_role: str | None = None


class ObservationCreateRequest(_Strict):
    kind: str = "VITAL_SIGNS"
    context: str = "WARD"
    values: dict[str, Any]


class ObservationOut(BaseModel):
    id: str
    kind: str
    context: str
    measured_at: datetime
    news2_score: int | None = None
    is_abnormal: bool
    gcs_total: int | None = None
    pain_nrs: int | None = None
    values: dict[str, Any]


class HandoverCreateRequest(_Strict):
    shift: str
    body: str = Field(min_length=3, max_length=8000)
    needs: str | None = Field(default=None, max_length=4000)
    received_by: str | None = Field(default=None, max_length=26)


class HandoverOut(BaseModel):
    id: str
    shift: str
    body: str
    needs: str | None = None
    recorded_at: datetime
    author_id: str
    received_by: str | None = None


class DischargeTypeOut(BaseModel):
    id: str
    code: str
    name_key: str
    outcome: str
    sdo_code: str | None = None


# -- convertitori ---------------------------------------------------------
def _bed_out(bed: BedView) -> BedOut:
    occupancy = None
    if bed.occupancy is not None:
        occupancy = BedOccupancyOut(
            admission_id=bed.occupancy.admission_id,
            patient_id=bed.occupancy.patient_id,
            chart_number=bed.occupancy.chart_number,
            full_name=bed.occupancy.full_name,
            sex=bed.occupancy.sex,
            admitted_at=bed.occupancy.admitted_at,
            responsible_doctor_id=bed.occupancy.responsible_doctor_id,
        )
    return BedOut(
        id=bed.id,
        code=bed.code,
        status=bed.status,
        isolation_capable=bed.isolation_capable,
        block_reason=bed.block_reason,
        occupancy=occupancy,
    )


def to_department_board(department: DepartmentBoard) -> DepartmentBoardOut:
    beds = department.beds
    return DepartmentBoardOut(
        id=department.id,
        code=department.code,
        name=department.name,
        kind=department.kind,
        total_beds=len(beds),
        occupied_beds=department.occupied,
        available_beds=department.available,
        blocked_beds=department.blocked,
        rooms=[
            RoomOut(
                id=room.id,
                code=room.code,
                name=room.name,
                beds=[_bed_out(bed) for bed in room.beds],
            )
            for room in department.rooms
        ],
    )


def to_bed(bed: Bed) -> BedOut2:
    return BedOut2(id=bed.id, code=bed.code, status=bed.status, block_reason=bed.block_reason)


def to_bed_history(row: dict) -> BedHistoryOut:
    return BedHistoryOut(
        id=row["id"],
        admission_id=row["admission_id"],
        from_at=row["from_at"],
        to_at=row["to_at"],
        patient_id=row["patient_id"],
        chart_number=row["chart_number"],
        full_name=f"{row['last_name']} {row['first_name']}".strip(),
    )


def to_transfer(row: Transfer) -> TransferOut:
    return TransferOut(
        id=row.id,
        from_department_id=row.from_department_id,
        to_department_id=row.to_department_id,
        from_bed_id=row.from_bed_id,
        to_bed_id=row.to_bed_id,
        occurred_at=row.occurred_at,
        reason=row.reason,
    )


def to_diagnosis(row: Diagnosis) -> DiagnosisOut:
    return DiagnosisOut(
        id=row.id,
        coding_system=row.coding_system,
        code=row.code,
        description=row.description_enc,
        kind=row.kind,
        diagnosed_at=row.diagnosed_at,
    )


def to_intervention(row: Intervention) -> InterventionOut:
    return InterventionOut(
        id=row.id,
        code=row.code,
        name=row.name_enc,
        started_at=row.started_at,
        ended_at=row.ended_at,
        outcome=row.outcome,
        surgeon_id=row.surgeon_id,
        theatre_room_id=row.theatre_room_id,
    )


def sdo_ready(admission: Admission) -> bool:
    return bool(
        admission.discharged_at
        and admission.discharge_outcome
        and admission.discharge_diagnosis_enc
        and admission.sdo_status != "DRAFT"
    )


def to_admission_summary(
    admission: Admission,
    encounter: Encounter,
    patient: Patient,
    *,
    state: str,
    bed: Bed | None = None,
    department_name: str | None = None,
) -> AdmissionSummaryOut:
    return AdmissionSummaryOut(
        id=admission.id,
        encounter_id=encounter.id,
        state=state,
        admission_type=admission.admission_type,
        admission_source=admission.admission_source,
        patient_id=patient.id,
        chart_number=patient.chart_number,
        patient_name=f"{patient.last_name} {patient.first_name}".strip(),
        sex=patient.sex,
        birth_date=patient.birth_date,
        department_id=encounter.department_id,
        department_name=department_name,
        room_id=bed.room_id if bed else None,
        bed_id=bed.id if bed else None,
        bed_code=bed.code if bed else None,
        admitted_at=admission.admitted_at,
        discharged_at=admission.discharged_at,
        los_days=admission.los_days,
        sdo_status=admission.sdo_status,
        sdo_ready=sdo_ready(admission),
        responsible_doctor_id=admission.responsible_doctor_id,
    )


def to_admission_detail(detail: AdmissionDetail) -> AdmissionDetailOut:
    summary = to_admission_summary(
        detail.admission,
        detail.encounter,
        detail.patient,
        state=detail.state,
        bed=detail.bed,
        department_name=detail.department.name if detail.department else None,
    )
    return AdmissionDetailOut(
        **summary.model_dump(),
        admitting_diagnosis=detail.admission.admitting_diagnosis_enc,
        icd10_admitting=detail.admission.icd10_admitting_enc,
        discharge_outcome=detail.admission.discharge_outcome,
        discharge_type_id=detail.admission.discharge_type_id,
        discharge_diagnosis=detail.admission.discharge_diagnosis_enc,
        icd10_discharge=detail.admission.icd10_discharge_enc,
        discharge_notes=detail.admission.discharge_notes_enc,
        discharge_cancelled_at=detail.admission.discharge_cancelled_at,
        discharge_cancel_reason=detail.admission.discharge_cancel_reason,
        transfers=[to_transfer(row) for row in detail.transfers],
        diagnoses=[to_diagnosis(row) for row in detail.diagnoses],
        interventions=[to_intervention(row) for row in detail.interventions],
    )


def to_note(row: ClinicalNote) -> NoteOut:
    return NoteOut(
        id=row.id,
        note_type=row.note_type,
        body=row.body_enc,
        corrects_note_id=row.corrects_note_id,
        recorded_at=row.recorded_at,
        author_id=row.author_id,
        author_role=row.author_role,
    )


def to_observation(row: Observation) -> ObservationOut:
    raw = row.values_json_enc or "{}"
    try:
        values = json.loads(raw)
    except ValueError:
        values = {}
    return ObservationOut(
        id=row.id,
        kind=row.kind,
        context=row.context,
        measured_at=row.measured_at,
        news2_score=row.news2_score,
        is_abnormal=row.is_abnormal,
        gcs_total=row.gcs_total,
        pain_nrs=row.pain_nrs,
        values=values if isinstance(values, dict) else {},
    )


def to_handover(row: NursingHandover) -> HandoverOut:
    return HandoverOut(
        id=row.id,
        shift=row.shift,
        body=row.body_enc,
        needs=row.needs_enc,
        recorded_at=row.recorded_at,
        author_id=row.author_id,
        received_by=row.received_by,
    )


def to_discharge_type(row: DischargeType) -> DischargeTypeOut:
    return DischargeTypeOut(
        id=row.id,
        code=row.code,
        name_key=row.name_key,
        outcome=row.outcome,
        sdo_code=row.sdo_code,
    )


__all__ = [
    "AdmissionCreateRequest",
    "AdmissionDetailOut",
    "AdmissionSummaryOut",
    "BedBlockRequest",
    "BedHistoryOut",
    "BedOut",
    "BedOut2",
    "CancelDischargeRequest",
    "DepartmentBoardOut",
    "DiagnosisCreateRequest",
    "DiagnosisOut",
    "DischargeRequest",
    "DischargeTypeOut",
    "HandoverCreateRequest",
    "HandoverOut",
    "InterventionCreateRequest",
    "InterventionOut",
    "NoteCreateRequest",
    "NoteOut",
    "ObservationCreateRequest",
    "ObservationOut",
    "RoomOut",
    "TransferOut",
    "TransferRequest",
    "to_admission_detail",
    "to_admission_summary",
    "to_bed",
    "to_bed_history",
    "to_department_board",
    "to_diagnosis",
    "to_discharge_type",
    "to_handover",
    "to_intervention",
    "to_note",
    "to_observation",
    "to_transfer",
]
