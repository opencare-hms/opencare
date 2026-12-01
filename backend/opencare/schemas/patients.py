# SPDX-License-Identifier: AGPL-3.0-or-later
"""Schemi dell'anagrafica pazienti (contratto ``/patients``)."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from opencare.db.models import (
    Patient,
    PatientAlert,
    PatientConsent,
    PatientIdentifier,
    PatientMerge,
    PatientNextOfKin,
    PatientStatus,
    PatientStatusHistory,
)
from opencare.schemas.common import UtcDatetime
from opencare.services.patients import PatientDetail, patient_age


# -- richieste ------------------------------------------------------------
class AlertInput(BaseModel):
    kind: str = Field(max_length=32)
    severity: str = Field(default="MEDIUM", max_length=16)
    description: str = Field(min_length=3, max_length=2000)


class NextOfKinInput(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    relationship: str | None = Field(default=None, max_length=64)
    phone: str | None = Field(default=None, max_length=64)
    is_legal_guardian: bool = False


class PatientCreateRequest(BaseModel):
    last_name: str = Field(min_length=1, max_length=120)
    first_name: str = Field(min_length=1, max_length=120)
    aliases: str | None = Field(default=None, max_length=500)
    birth_date: date | None = None
    birth_place: str | None = Field(default=None, max_length=120)
    sex: str | None = Field(default=None, max_length=1)
    blood_group: str | None = Field(default=None, max_length=8)
    nationality: str | None = Field(default=None, max_length=64)
    fiscal_code: str | None = Field(default=None, max_length=32)
    health_card: str | None = Field(default=None, max_length=32)
    stp_code: str | None = Field(default=None, max_length=32)
    eni_code: str | None = Field(default=None, max_length=32)
    phone: str | None = Field(default=None, max_length=64)
    email: str | None = Field(default=None, max_length=254)
    address: str | None = Field(default=None, max_length=500)
    allergies: str | None = Field(default=None, max_length=2000)
    clinical_notes: str | None = Field(default=None, max_length=4000)
    identity_confirmed: bool = True
    alerts: list[AlertInput] = Field(default_factory=list)
    next_of_kin: list[NextOfKinInput] = Field(default_factory=list)


class PatientUpdateRequest(BaseModel):
    # I campi non previsti arrivano al service, che risponde con un errore di
    # dominio esplicito (patient.field_not_editable) invece di ignorarli.
    model_config = ConfigDict(extra="allow")

    last_name: str | None = Field(default=None, min_length=1, max_length=120)
    first_name: str | None = Field(default=None, min_length=1, max_length=120)
    aliases: str | None = Field(default=None, max_length=500)
    birth_date: date | None = None
    birth_place: str | None = Field(default=None, max_length=120)
    sex: str | None = Field(default=None, max_length=1)
    blood_group: str | None = Field(default=None, max_length=8)
    nationality: str | None = Field(default=None, max_length=64)
    fiscal_code: str | None = Field(default=None, max_length=32)
    health_card: str | None = Field(default=None, max_length=32)
    stp_code: str | None = Field(default=None, max_length=32)
    eni_code: str | None = Field(default=None, max_length=32)
    phone: str | None = Field(default=None, max_length=64)
    email: str | None = Field(default=None, max_length=254)
    address: str | None = Field(default=None, max_length=500)
    allergies: str | None = Field(default=None, max_length=2000)
    clinical_notes: str | None = Field(default=None, max_length=4000)
    identity_confirmed: bool | None = None


class ProvisionalCreateRequest(BaseModel):
    sex: str | None = Field(default=None, max_length=1)
    phone: str | None = Field(default=None, max_length=64)
    address: str | None = Field(default=None, max_length=500)


class ConfirmIdentityRequest(BaseModel):
    last_name: str = Field(min_length=1, max_length=120)
    first_name: str = Field(min_length=1, max_length=120)
    aliases: str | None = Field(default=None, max_length=500)
    birth_date: date | None = None
    birth_place: str | None = Field(default=None, max_length=120)
    sex: str | None = Field(default=None, max_length=1)
    blood_group: str | None = Field(default=None, max_length=8)
    nationality: str | None = Field(default=None, max_length=64)
    fiscal_code: str | None = Field(default=None, max_length=32)
    health_card: str | None = Field(default=None, max_length=32)
    stp_code: str | None = Field(default=None, max_length=32)
    eni_code: str | None = Field(default=None, max_length=32)


class IdentifierCreateRequest(BaseModel):
    kind: str = Field(max_length=24)
    value: str = Field(min_length=2, max_length=64)
    valid_from: date | None = None
    valid_to: date | None = None
    issuer: str | None = Field(default=None, max_length=120)


class VoidRequest(BaseModel):
    reason: str = Field(min_length=5, max_length=400)


class AlertCreateRequest(BaseModel):
    kind: str = Field(max_length=32)
    severity: str = Field(default="MEDIUM", max_length=16)
    description: str = Field(min_length=3, max_length=2000)


class ConsentCreateRequest(BaseModel):
    kind: str = Field(max_length=32)
    granted: bool = True
    version: str | None = Field(default=None, max_length=24)
    template_id: str | None = Field(default=None, max_length=26)
    document_id: str | None = Field(default=None, max_length=26)
    notes: str | None = Field(default=None, max_length=2000)


class StatusOverrideRequest(BaseModel):
    location_type: str = Field(default="NONE", max_length=32)
    clinical_condition: str = Field(default="STABLE", max_length=16)
    department_id: str | None = Field(default=None, max_length=26)
    room_id: str | None = Field(default=None, max_length=26)
    bed_id: str | None = Field(default=None, max_length=26)
    reason: str = Field(min_length=10, max_length=400)


class MergePreviewRequest(BaseModel):
    source_id: str = Field(min_length=26, max_length=26)
    target_id: str = Field(min_length=26, max_length=26)


class MergeRequest(MergePreviewRequest):
    reason: str = Field(min_length=10, max_length=400)
    confirm_token: str = Field(min_length=16, max_length=64)


class MergeUndoRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=400)


class AnonymizeRequest(BaseModel):
    reason: str = Field(min_length=10, max_length=400)


# -- risposte -------------------------------------------------------------
class PatientSummaryOut(BaseModel):
    id: str
    chart_number: str
    last_name: str
    first_name: str
    birth_date: date | None = None
    age: int | None = None
    sex: str
    status: str
    identity_confirmed: bool
    is_provisional: bool
    provisional_code: str | None = None
    merged_into_id: str | None = None


class IdentifierOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    kind: str
    value: str
    valid_from: date | None = None
    valid_to: date | None = None
    issuer: str | None = None
    voided_at: UtcDatetime | None = None
    void_reason: str | None = None


class AlertOut(BaseModel):
    id: str
    kind: str
    severity: str
    description: str
    active: bool
    active_from: UtcDatetime
    active_to: UtcDatetime | None = None
    close_reason: str | None = None


class ConsentOut(BaseModel):
    id: str
    kind: str
    granted: bool
    version: str | None = None
    document_id: str | None = None
    granted_at: UtcDatetime
    revoked_at: UtcDatetime | None = None
    notes: str | None = None


class NextOfKinOut(BaseModel):
    id: str
    full_name: str
    relationship: str | None = None
    phone: str | None = None
    is_legal_guardian: bool


class StatusOut(BaseModel):
    patient_id: str
    location_type: str
    clinical_condition: str
    department_id: str | None = None
    room_id: str | None = None
    bed_id: str | None = None
    updated_at: UtcDatetime | None = None


class StatusHistoryOut(BaseModel):
    id: str
    location_type: str
    clinical_condition: str
    department_id: str | None = None
    bed_id: str | None = None
    source_event: str
    from_at: UtcDatetime
    to_at: UtcDatetime | None = None


class PatientDetailOut(PatientSummaryOut):
    aliases: str | None = None
    birth_place: str | None = None
    blood_group: str | None = None
    nationality: str | None = None
    fiscal_code: str | None = None
    health_card: str | None = None
    stp_code: str | None = None
    eni_code: str | None = None
    phone: str | None = None
    email: str | None = None
    address: str | None = None
    allergies: str | None = None
    clinical_notes: str | None = None
    anonymized_at: UtcDatetime | None = None
    version: int
    created_at: UtcDatetime | None = None
    updated_at: UtcDatetime | None = None
    identifiers: list[IdentifierOut] = Field(default_factory=list)
    alerts: list[AlertOut] = Field(default_factory=list)
    consents: list[ConsentOut] = Field(default_factory=list)
    next_of_kin: list[NextOfKinOut] = Field(default_factory=list)
    # ``status`` nella sintesi è lo stato della cartella; il luogo corrente
    # del paziente è esposto separatamente per non collidere.
    current_status: StatusOut | None = None
    status_history: list[StatusHistoryOut] = Field(default_factory=list)


class DuplicateOut(BaseModel):
    id: str
    chart_number: str
    last_name: str
    first_name: str
    birth_date: date | None = None
    score: int
    reasons: list[str] = Field(default_factory=list)


class MergePreviewOut(BaseModel):
    source_id: str
    target_id: str
    score: int
    reasons: list[str] = Field(default_factory=list)
    counts: dict[str, int] = Field(default_factory=dict)
    confirm_token: str


class MergeOut(BaseModel):
    id: str
    source_patient_id: str
    target_patient_id: str
    match_score: int
    reason: str
    executed_at: UtcDatetime
    undone_at: UtcDatetime | None = None


# -- convertitori ---------------------------------------------------------
def to_summary(patient: Patient) -> PatientSummaryOut:
    return PatientSummaryOut(
        id=patient.id,
        chart_number=patient.chart_number,
        last_name=patient.last_name,
        first_name=patient.first_name,
        birth_date=patient.birth_date,
        age=patient_age(patient),
        sex=patient.sex,
        status=patient.status,
        identity_confirmed=patient.identity_confirmed,
        is_provisional=patient.is_provisional,
        provisional_code=patient.provisional_code,
        merged_into_id=patient.merged_into_id,
    )


def to_identifier(identifier: PatientIdentifier) -> IdentifierOut:
    return IdentifierOut(
        id=identifier.id,
        kind=identifier.kind,
        value=identifier.value,
        valid_from=identifier.valid_from,
        valid_to=identifier.valid_to,
        issuer=identifier.issuer,
        voided_at=identifier.voided_at,
        void_reason=identifier.void_reason,
    )


def to_alert(alert: PatientAlert) -> AlertOut:
    return AlertOut(
        id=alert.id,
        kind=alert.kind,
        severity=alert.severity,
        description=alert.description,
        active=alert.active_to is None,
        active_from=alert.active_from,
        active_to=alert.active_to,
        close_reason=alert.close_reason,
    )


def to_consent(consent: PatientConsent) -> ConsentOut:
    return ConsentOut(
        id=consent.id,
        kind=consent.kind,
        granted=consent.granted,
        version=consent.version,
        document_id=consent.document_id,
        granted_at=consent.granted_at,
        revoked_at=consent.revoked_at,
        notes=consent.notes_enc,
    )


def to_next_of_kin(kin: PatientNextOfKin) -> NextOfKinOut:
    return NextOfKinOut(
        id=kin.id,
        full_name=kin.full_name,
        relationship=kin.relationship,
        phone=kin.phone_enc,
        is_legal_guardian=kin.is_legal_guardian,
    )


def to_status(status: PatientStatus | None, patient_id: str) -> StatusOut:
    if status is None:
        return StatusOut(patient_id=patient_id, location_type="NONE", clinical_condition="STABLE")
    return StatusOut(
        patient_id=status.patient_id,
        location_type=status.location_type,
        clinical_condition=status.clinical_condition,
        department_id=status.department_id,
        room_id=status.room_id,
        bed_id=status.bed_id,
        updated_at=status.updated_at,
    )


def to_status_history(row: PatientStatusHistory) -> StatusHistoryOut:
    return StatusHistoryOut(
        id=row.id,
        location_type=row.location_type,
        clinical_condition=row.clinical_condition,
        department_id=row.department_id,
        bed_id=row.bed_id,
        source_event=row.source_event,
        from_at=row.from_at,
        to_at=row.to_at,
    )


def to_detail(detail: PatientDetail) -> PatientDetailOut:
    patient = detail.patient
    summary = to_summary(patient)
    return PatientDetailOut(
        **summary.model_dump(),
        aliases=patient.aliases,
        birth_place=patient.birth_place,
        blood_group=patient.blood_group,
        nationality=patient.nationality,
        fiscal_code=patient.fiscal_code,
        health_card=patient.health_card,
        stp_code=patient.stp_code,
        eni_code=patient.eni_code,
        phone=patient.phone,
        email=patient.email,
        address=patient.address,
        allergies=patient.allergies,
        clinical_notes=patient.clinical_notes,
        anonymized_at=patient.anonymized_at,
        version=patient.version,
        created_at=patient.created_at,
        updated_at=patient.updated_at,
        identifiers=[to_identifier(item) for item in detail.identifiers],
        alerts=[to_alert(item) for item in detail.alerts],
        consents=[to_consent(item) for item in detail.consents],
        next_of_kin=[to_next_of_kin(item) for item in detail.next_of_kin],
        current_status=to_status(detail.status, patient.id),
        status_history=[to_status_history(item) for item in detail.status_history],
    )


def to_merge(merge: PatientMerge) -> MergeOut:
    return MergeOut(
        id=merge.id,
        source_patient_id=merge.source_patient_id,
        target_patient_id=merge.target_patient_id,
        match_score=merge.match_score,
        reason=merge.reason,
        executed_at=merge.executed_at,
        undone_at=merge.undone_at,
    )


def to_duplicate(candidate: dict[str, Any]) -> DuplicateOut:
    return DuplicateOut(**candidate)


def utc_or_none(value: datetime | None) -> str | None:
    return value.isoformat() if value else None
