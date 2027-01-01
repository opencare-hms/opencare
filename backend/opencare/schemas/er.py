# SPDX-License-Identifier: AGPL-3.0-or-later
"""Schemi HTTP del Pronto Soccorso (docs/04-api.md §5)."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from opencare.db.models import (
    ErAccess,
    ErClosure,
    ErConsultation,
    ErFamilyCommunication,
    ErMedicationAdmin,
    ErNote,
    ErProcedure,
    ErStateTransition,
    ErTriage,
    FastTrack,
    Patient,
    TriageCode,
    TriageRule,
)
from opencare.services.er import BoardAccess, ErAccessDetail, ErBoard


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


# -- accessi --------------------------------------------------------------
class AccessCreateRequest(_Strict):
    patient_id: str | None = Field(default=None, max_length=26)
    last_name: str | None = Field(default=None, max_length=120)
    first_name: str | None = Field(default=None, max_length=120)
    birth_date: date | None = None
    sex: str | None = Field(default=None, max_length=1)
    birth_place: str | None = Field(default=None, max_length=120)
    fiscal_code: str | None = Field(default=None, max_length=16)
    phone: str | None = Field(default=None, max_length=40)
    address: str | None = Field(default=None, max_length=200)
    force: bool = False
    arrival_mode: str = "WALK_IN"
    chief_complaint: str | None = Field(default=None, max_length=2000)
    arrival_notes: str | None = Field(default=None, max_length=2000)
    referral_source: str | None = Field(default=None, max_length=160)
    source: str = "ONLINE"
    client_created_at: datetime | None = None

    @model_validator(mode="after")
    def _patient_or_minimal(self) -> AccessCreateRequest:
        if self.patient_id:
            return self
        if not (self.last_name and self.first_name):
            raise ValueError("patient_id oppure last_name/first_name sono obbligatori")
        return self


class AnonymousAccessRequest(_Strict):
    arrival_mode: str = "AMBULANCE"
    sex: str = "U"
    chief_complaint: str | None = Field(default=None, max_length=2000)
    arrival_notes: str | None = Field(default=None, max_length=2000)
    phone: str | None = Field(default=None, max_length=40)
    address: str | None = Field(default=None, max_length=200)
    idempotency_key: str | None = Field(default=None, max_length=80)
    source: str = "ONLINE"


class AccessPatchRequest(_Strict):
    arrival_mode: str | None = None
    referral_source: str | None = Field(default=None, max_length=160)
    arrival_notes: str | None = Field(default=None, max_length=2000)
    chief_complaint: str | None = Field(default=None, max_length=2000)


class TriageRequest(_Strict):
    code_assigned: str | None = None
    override_reason: str | None = Field(default=None, max_length=1000)
    chief_complaint: str | None = Field(default=None, max_length=2000)
    systolic_bp: int | None = Field(default=None, ge=40, le=300)
    diastolic_bp: int | None = Field(default=None, ge=20, le=200)
    heart_rate: int | None = Field(default=None, ge=20, le=250)
    respiratory_rate: int | None = Field(default=None, ge=4, le=60)
    spo2: int | None = Field(default=None, ge=50, le=100)
    temperature: float | None = Field(default=None, ge=30, le=45)
    glucose: int | None = Field(default=None, ge=10, le=900)
    pain_nrs: int | None = Field(default=None, ge=0, le=10)
    gcs_total: int | None = Field(default=None, ge=3, le=15)
    on_oxygen: bool = False
    consciousness: str | None = Field(default=None, max_length=1)
    pregnant: bool = False
    trauma: bool = False
    pathways: str | None = Field(default=None, max_length=160)
    nurse_notes: str | None = Field(default=None, max_length=4000)
    fast_track_id: str | None = Field(default=None, max_length=26)


class SuggestionRequest(_Strict):
    systolic_bp: int | None = None
    diastolic_bp: int | None = None
    heart_rate: int | None = None
    respiratory_rate: int | None = None
    spo2: int | None = None
    temperature: float | None = None
    glucose: int | None = None
    pain_nrs: int | None = None
    gcs_total: int | None = None
    on_oxygen: bool = False
    consciousness: str | None = None
    pregnant: bool = False
    trauma: bool = False


class SuggestionOut(BaseModel):
    code: str | None = None
    score: int
    matched_rules: list[str]
    explanations: list[str]


class TransitionRequest(_Strict):
    to_state: str
    reason: str | None = Field(default=None, max_length=1000)
    clinician_id: str | None = Field(default=None, max_length=26)
    proposed_department_id: str | None = Field(default=None, max_length=26)
    admission_id: str | None = Field(default=None, max_length=26)


class AssignmentRequest(_Strict):
    room_id: str = Field(min_length=1, max_length=26)
    clinician_id: str | None = Field(default=None, max_length=26)


class NoteCreateRequest(_Strict):
    note_type: str = "MEDICAL"
    body: str = Field(min_length=3, max_length=8000)


class NoteCorrectionRequest(_Strict):
    body: str = Field(min_length=3, max_length=8000)


class ObservationRequest(_Strict):
    kind: str = "VITAL_SIGNS"
    values: dict[str, Any]


class MedicationRequest(_Strict):
    drug_name: str = Field(min_length=2, max_length=200)
    dose: str = Field(min_length=1, max_length=80)
    route: str = Field(min_length=1, max_length=40)
    notes: str | None = Field(default=None, max_length=1000)


class ProcedureRequest(_Strict):
    code: str | None = Field(default=None, max_length=16)
    description: str = Field(min_length=3, max_length=500)
    notes: str | None = Field(default=None, max_length=1000)


class ConsultationRequest(_Strict):
    specialty: str = Field(min_length=2, max_length=80)


class ConsultationAnswerRequest(_Strict):
    outcome: str = Field(min_length=3, max_length=4000)
    consultant_id: str | None = Field(default=None, max_length=26)


class FamilyCommunicationRequest(_Strict):
    recipient_name: str = Field(min_length=2, max_length=120)
    relationship: str | None = Field(default=None, max_length=60)
    content: str = Field(min_length=3, max_length=2000)


class ClosureRequest(_Strict):
    outcome: str
    anamnesis: str | None = Field(default=None, max_length=8000)
    objective_exam: str | None = Field(default=None, max_length=8000)
    diagnosis: str | None = Field(default=None, max_length=4000)
    icd10_code: str | None = Field(default=None, max_length=16)
    therapy: str | None = Field(default=None, max_length=4000)
    prognosis: str | None = Field(default=None, max_length=2000)
    discharge_instructions: str | None = Field(default=None, max_length=4000)
    follow_up: str | None = Field(default=None, max_length=2000)
    destination: str | None = Field(default=None, max_length=160)
    closure_reason: str | None = Field(default=None, max_length=1000)
    ticket_exempt: bool = False
    doctor_id: str | None = Field(default=None, max_length=26)
    notes: str | None = Field(default=None, max_length=4000)
    appointments: list[dict[str, Any]] | None = None
    drugs: list[dict[str, Any]] | None = None


# -- output ---------------------------------------------------------------
class AccessSummaryOut(BaseModel):
    id: str
    access_number: str
    patient_id: str
    chart_number: str
    patient_name: str
    sex: str
    birth_date: date | None = None
    state: str
    arrival_mode: str
    triage_code: str | None = None
    room_id: str | None = None
    room_code: str | None = None
    clinician_id: str | None = None
    registered_at: datetime
    triaged_at: datetime | None = None
    closed_at: datetime | None = None
    wait_target_minutes: int | None = None
    is_anonymous: bool
    ticket_due: bool | None = None


class TriageOut(BaseModel):
    id: str
    sequence: int
    code_assigned: str
    code_suggested: str | None = None
    override_reason: str | None = None
    news2: int | None = None
    assessed_at: datetime
    nurse_id: str | None = None
    systolic_bp: int | None = None
    diastolic_bp: int | None = None
    heart_rate: int | None = None
    respiratory_rate: int | None = None
    spo2: int | None = None
    temperature: float | None = None
    pain_nrs: int | None = None
    gcs_total: int | None = None
    pregnant: bool
    trauma: bool


class TransitionOut(BaseModel):
    id: str
    from_state: str | None = None
    to_state: str
    reason: str | None = None
    occurred_at: datetime
    duration_seconds: int | None = None
    forced: bool


class ClosureOut(BaseModel):
    id: str
    outcome: str
    diagnosis: str | None = None
    icd10_code: str | None = None
    therapy: str | None = None
    destination: str | None = None
    closed_at: datetime
    doctor_id: str | None = None
    ticket_due: bool


class AccessDetailOut(AccessSummaryOut):
    chief_complaint: str | None = None
    arrival_notes: str | None = None
    referral_source: str | None = None
    proposed_department_id: str | None = None
    source: str
    state_version: int
    triages: list[TriageOut]
    transitions: list[TransitionOut]
    closure: ClosureOut | None = None


class NoteOut(BaseModel):
    id: str
    note_type: str
    body: str
    corrects_note_id: str | None = None
    recorded_at: datetime
    author_id: str
    author_role: str | None = None


class ConsultationOut(BaseModel):
    id: str
    specialty: str
    status: str
    requested_at: datetime
    answered_at: datetime | None = None
    consultant_id: str | None = None
    outcome: str | None = None


class MedicationOut(BaseModel):
    id: str
    drug_name: str
    dose: str
    route: str
    administered_at: datetime
    administered_by: str


class ProcedureOut(BaseModel):
    id: str
    code: str
    description: str
    performed_at: datetime
    performed_by: str | None = None


class FamilyCommunicationOut(BaseModel):
    id: str
    recipient_name: str
    relationship: str | None = None
    content: str
    occurred_at: datetime
    author_id: str


class BoardAccessOut(BaseModel):
    id: str
    access_number: str
    patient_id: str
    chart_number: str
    patient_name: str
    sex: str
    birth_date: date | None = None
    state: str
    triage_code: str | None = None
    room_code: str | None = None
    clinician_name: str | None = None
    door_to_triage_minutes: int | None = None
    waiting_minutes: int | None = None
    total_minutes: int
    overdue: bool


class BoardRoomOut(BaseModel):
    id: str
    code: str
    name: str
    kind: str
    capacity: int
    occupancy: int
    available: int


class BoardOut(BaseModel):
    generated_at: datetime
    accesses: list[BoardAccessOut]
    rooms: list[BoardRoomOut]
    counts_by_color: dict[str, int]
    waiting_count: int
    boarding_count: int


class MetricsOut(BaseModel):
    from_: datetime = Field(alias="from")
    to: datetime
    registered: int
    closed: int
    abandoned: int
    abandonment_rate: float
    door_to_triage: dict[str, Any]
    triage_to_visit: dict[str, Any]
    length_of_stay: dict[str, Any]
    color_mix: dict[str, int]


class OvercrowdingOut(BaseModel):
    capacity: int
    active: int
    occupancy_ratio: float | None = None
    boarding: int
    red: int
    level: str
    thresholds: dict[str, Any]
    departments: list[dict[str, Any]]


class TriageCodeOut(BaseModel):
    id: str
    code: str
    label_key: str
    color_hex: str
    target_minutes: int
    reassessment_minutes: int
    priority: int


class TriageRuleOut(BaseModel):
    id: str
    name: str
    priority: int
    output_code: str
    score: int
    explanation_key: str
    active: bool


class FastTrackOut(BaseModel):
    id: str
    code: str
    name: str
    target_minutes: int
    department_id: str | None = None


# -- convertitori ---------------------------------------------------------
def to_access_summary(row: dict) -> AccessSummaryOut:
    return AccessSummaryOut(
        id=row["id"],
        access_number=row["access_number"],
        patient_id=row["patient_id"],
        chart_number=row["chart_number"],
        patient_name=f"{row['last_name']} {row['first_name']}".strip(),
        sex=row["sex"],
        birth_date=row["birth_date"],
        state=row["state"],
        arrival_mode=row["arrival_mode"],
        triage_code=row["current_triage_code"],
        room_id=row["current_room_id"],
        room_code=row.get("room_code"),
        clinician_id=row["current_clinician_id"],
        registered_at=row["registered_at"],
        triaged_at=row["triaged_at"],
        closed_at=row["closed_at"],
        wait_target_minutes=row["wait_target_minutes"],
        is_anonymous=bool(row["is_anonymous"]),
        ticket_due=row.get("ticket_due"),
    )


def to_triage(row: ErTriage) -> TriageOut:
    return TriageOut(
        id=row.id,
        sequence=row.sequence,
        code_assigned=row.code_assigned,
        code_suggested=row.code_suggested,
        override_reason=row.override_reason,
        news2=row.news2,
        assessed_at=row.assessed_at,
        nurse_id=row.nurse_id,
        systolic_bp=row.pa_systolic,
        diastolic_bp=row.pa_diastolic,
        heart_rate=row.heart_rate,
        respiratory_rate=row.respiratory_rate,
        spo2=row.spo2,
        temperature=float(row.temperature) if row.temperature is not None else None,
        pain_nrs=row.pain_nrs,
        gcs_total=row.gcs_total,
        pregnant=row.pregnant,
        trauma=row.trauma,
    )


def to_transition(row: ErStateTransition) -> TransitionOut:
    return TransitionOut(
        id=row.id,
        from_state=row.from_state,
        to_state=row.to_state,
        reason=row.reason,
        occurred_at=row.occurred_at,
        duration_seconds=row.duration_seconds,
        forced=row.forced,
    )


def to_closure(row: ErClosure) -> ClosureOut:
    return ClosureOut(
        id=row.id,
        outcome=row.outcome,
        diagnosis=row.diagnosis_enc,
        icd10_code=row.icd10_code,
        therapy=row.therapy_enc,
        destination=row.destination,
        closed_at=row.closed_at,
        doctor_id=row.doctor_id,
        ticket_due=row.ticket_due,
    )


def _summary_fields(
    access: ErAccess,
    patient: Patient,
    room_code: str | None,
) -> dict[str, Any]:
    return {
        "id": access.id,
        "access_number": access.access_number,
        "patient_id": patient.id,
        "chart_number": patient.chart_number,
        "patient_name": f"{patient.last_name} {patient.first_name}".strip(),
        "sex": patient.sex,
        "birth_date": patient.birth_date,
        "state": access.state,
        "arrival_mode": access.arrival_mode,
        "triage_code": access.current_triage_code,
        "room_id": access.current_room_id,
        "room_code": room_code,
        "clinician_id": access.current_clinician_id,
        "registered_at": access.registered_at,
        "triaged_at": access.triaged_at,
        "closed_at": access.closed_at,
        "wait_target_minutes": access.wait_target_minutes,
        "is_anonymous": access.is_anonymous,
        "ticket_due": None,
    }


def to_access_detail(detail: ErAccessDetail) -> AccessDetailOut:
    fields = _summary_fields(
        detail.access, detail.patient, detail.room.code if detail.room else None
    )
    return AccessDetailOut(
        **fields,
        chief_complaint=detail.access.chief_complaint_enc,
        arrival_notes=detail.access.arrival_notes_enc,
        referral_source=detail.access.referral_source,
        proposed_department_id=detail.access.proposed_department_id,
        source=detail.access.source,
        state_version=detail.access.state_version,
        triages=[to_triage(row) for row in detail.triages],
        transitions=[to_transition(row) for row in detail.transitions],
        closure=to_closure(detail.closure) if detail.closure else None,
    )


def to_note(row: ErNote) -> NoteOut:
    return NoteOut(
        id=row.id,
        note_type=row.note_type,
        body=row.body_enc,
        corrects_note_id=row.corrects_note_id,
        recorded_at=row.recorded_at,
        author_id=row.author_id,
        author_role=row.author_role,
    )


def to_consultation(row: ErConsultation) -> ConsultationOut:
    return ConsultationOut(
        id=row.id,
        specialty=row.specialty,
        status=row.status,
        requested_at=row.requested_at,
        answered_at=row.answered_at,
        consultant_id=row.consultant_id,
        outcome=row.outcome_enc,
    )


def to_medication(row: ErMedicationAdmin) -> MedicationOut:
    return MedicationOut(
        id=row.id,
        drug_name=row.drug_name_enc,
        dose=row.dose,
        route=row.route,
        administered_at=row.administered_at,
        administered_by=row.administered_by,
    )


def to_procedure(row: ErProcedure) -> ProcedureOut:
    return ProcedureOut(
        id=row.id,
        code=row.code,
        description=row.description_enc,
        performed_at=row.performed_at,
        performed_by=row.performed_by,
    )


def to_family_communication(row: ErFamilyCommunication) -> FamilyCommunicationOut:
    return FamilyCommunicationOut(
        id=row.id,
        recipient_name=row.recipient_name,
        relationship=row.relationship,
        content=row.content_enc,
        occurred_at=row.occurred_at,
        author_id=row.author_id,
    )


def to_board_item(item: BoardAccess) -> BoardAccessOut:
    return BoardAccessOut(
        id=item.access.id,
        access_number=item.access.access_number,
        patient_id=item.patient.id,
        chart_number=item.patient.chart_number,
        patient_name=f"{item.patient.last_name} {item.patient.first_name}".strip(),
        sex=item.patient.sex,
        birth_date=item.patient.birth_date,
        state=item.access.state,
        triage_code=item.color,
        room_code=item.room_code,
        clinician_name=item.clinician_name,
        door_to_triage_minutes=item.door_to_triage_minutes,
        waiting_minutes=item.waiting_minutes,
        total_minutes=item.total_minutes,
        overdue=item.overdue,
    )


def to_board(board: ErBoard) -> BoardOut:
    return BoardOut(
        generated_at=board.generated_at,
        accesses=[to_board_item(item) for item in board.accesses],
        rooms=[
            BoardRoomOut(
                id=room["id"],
                code=room["code"],
                name=room["name"],
                kind=room["kind"],
                capacity=room["capacity"],
                occupancy=room["occupancy"],
                available=room["available"],
            )
            for room in board.rooms
        ],
        counts_by_color=board.counts_by_color,
        waiting_count=board.waiting_count,
        boarding_count=board.boarding_count,
    )


def to_metrics(data: dict[str, Any]) -> MetricsOut:
    return MetricsOut(
        **{
            "from": data["from"],
            "to": data["to"],
            "registered": data["registered"],
            "closed": data["closed"],
            "abandoned": data["abandoned"],
            "abandonment_rate": data["abandonment_rate"],
            "door_to_triage": data["door_to_triage"],
            "triage_to_visit": data["triage_to_visit"],
            "length_of_stay": data["length_of_stay"],
            "color_mix": data["color_mix"],
        }
    )


def to_triage_code(row: TriageCode) -> TriageCodeOut:
    return TriageCodeOut(
        id=row.id,
        code=row.code,
        label_key=row.label_key,
        color_hex=row.color_hex,
        target_minutes=row.target_minutes,
        reassessment_minutes=row.reassessment_minutes,
        priority=row.priority,
    )


def to_triage_rule(row: TriageRule) -> TriageRuleOut:
    return TriageRuleOut(
        id=row.id,
        name=row.name,
        priority=row.priority,
        output_code=row.output_code,
        score=row.score,
        explanation_key=row.explanation_key,
        active=row.active,
    )


def to_fast_track(row: FastTrack) -> FastTrackOut:
    return FastTrackOut(
        id=row.id,
        code=row.code,
        name=row.name,
        target_minutes=row.target_minutes,
        department_id=row.department_id,
    )
