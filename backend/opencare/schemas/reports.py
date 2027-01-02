# SPDX-License-Identifier: AGPL-3.0-or-later
"""Schemi HTTP della refertazione (docs/04 §6)."""

from __future__ import annotations

import json
from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from opencare.db.models import (
    ReportArtifact,
    ReportDelivery,
    ReportSignature,
    ReportTemplate,
    ReportVersion,
)
from opencare.schemas.common import UtcDatetime
from opencare.services.reports import ReportDetail


class ReportCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    patient_id: str = Field(min_length=1)
    encounter_id: str | None = None
    template_id: str | None = None
    kind: str | None = None
    content: dict[str, Any] = Field(default_factory=dict)
    plain_text: str | None = None
    diagnosis: str | None = None
    icd10_code: str | None = None


class ReportVersionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content: dict[str, Any] | None = None
    plain_text: str | None = None
    diagnosis: str | None = None
    icd10_code: str | None = None


class ReportVersionPatchRequest(ReportVersionRequest):
    pass


class ReasonRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(min_length=1, max_length=1000)


class AddendumRequest(ReportVersionRequest):
    reason: str = Field(min_length=1, max_length=1000)


class SignRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    signature_method: str = "SIMPLE"


class DeliveryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    channel: str
    recipient: str | None = None
    acknowledgement: str | None = None


class PreviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    template_id: str | None = None
    content: dict[str, Any] = Field(default_factory=dict)
    plain_text: str | None = None
    diagnosis: str | None = None
    icd10_code: str | None = None


class TemplateVariableOut(BaseModel):
    key: str
    label_key: str | None = None
    type: str | None = None


class ReportTemplateOut(BaseModel):
    id: str
    code: str
    name_key: str
    specialty: str | None
    kind: str
    active: bool
    variables: list[TemplateVariableOut] = Field(default_factory=list)


class ReportVersionOut(BaseModel):
    id: str
    report_id: str
    version_no: int
    status: str
    content: dict[str, Any]
    plain_text: str | None
    diagnosis: str | None
    icd10_code: str | None
    body_hash: str
    addendum_of_version_id: str | None
    rectification_reason: str | None
    author_id: str
    created_at: UtcDatetime


class SignatureOut(BaseModel):
    id: str
    signature_method: str
    signer_id: str
    signer_role: str | None
    document_hash: str
    hash_algorithm: str
    signed_at: UtcDatetime


class ArtifactOut(BaseModel):
    id: str
    kind: str
    sha256: str
    size_bytes: int
    storage_path: str
    generated_at: UtcDatetime
    renderer: str


class ReportSummaryOut(BaseModel):
    id: str
    patient_id: str
    encounter_id: str | None
    kind: str
    status: str
    template_id: str | None
    current_version_id: str | None
    chart_number: str
    patient_name: str
    sex: str | None
    birth_date: date | None
    version_no: int | None
    diagnosis: str | None
    icd10_code: str | None
    created_at: UtcDatetime
    source_type: str | None = None
    source_id: str | None = None


class ReportDetailOut(BaseModel):
    report: ReportSummaryOut
    current_version: ReportVersionOut | None
    versions: list[ReportVersionOut]
    signature: SignatureOut | None
    artifact: ArtifactOut | None


class DeliveryOut(BaseModel):
    id: str
    report_id: str
    report_version_id: str
    channel: str
    recipient: str | None
    delivered_at: UtcDatetime
    delivered_by: str
    acknowledgement: str | None


class SignOut(BaseModel):
    signature: SignatureOut
    artifact: ArtifactOut


class VerificationOut(BaseModel):
    report_id: str
    version_no: int
    status: str
    stored_hash: str
    recomputed_hash: str
    hash_matches: bool
    signature_hash_matches: bool | None
    artifact_sha256: str | None
    artifact_matches: bool | None
    signed_at: datetime | None
    signer_id: str | None


def _content(version: ReportVersion) -> dict[str, Any]:
    raw = version.content_json_enc
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
    except ValueError:
        return {"text": raw}
    return parsed if isinstance(parsed, dict) else {"text": raw}


def to_version(version: ReportVersion) -> ReportVersionOut:
    return ReportVersionOut(
        id=version.id,
        report_id=version.report_id,
        version_no=version.version_no,
        status=version.status,
        content=_content(version),
        plain_text=version.plain_text_enc,
        diagnosis=version.diagnosis_enc,
        icd10_code=version.icd10_code,
        body_hash=version.body_hash,
        addendum_of_version_id=version.addendum_of_version_id,
        rectification_reason=version.rectification_reason_enc,
        author_id=version.author_id,
        created_at=version.created_at,
    )


def to_signature(signature: ReportSignature) -> SignatureOut:
    return SignatureOut(
        id=signature.id,
        signature_method=signature.signature_method,
        signer_id=signature.signer_id,
        signer_role=signature.signer_role,
        document_hash=signature.document_hash,
        hash_algorithm=signature.hash_algorithm,
        signed_at=signature.signed_at,
    )


def to_artifact(artifact: ReportArtifact) -> ArtifactOut:
    return ArtifactOut(
        id=artifact.id,
        kind=artifact.kind,
        sha256=artifact.sha256,
        size_bytes=artifact.size_bytes,
        storage_path=artifact.storage_path,
        generated_at=artifact.generated_at,
        renderer=artifact.renderer,
    )


def to_summary(row: dict[str, Any]) -> ReportSummaryOut:
    return ReportSummaryOut(
        id=row["id"],
        patient_id=row["patient_id"],
        encounter_id=row.get("encounter_id"),
        kind=row["kind"],
        status=row["status"],
        template_id=row.get("template_id"),
        current_version_id=row.get("current_version_id"),
        chart_number=row["chart_number"],
        patient_name=f"{row['last_name']} {row['first_name']}".strip(),
        sex=row.get("sex"),
        birth_date=row.get("birth_date"),
        version_no=row.get("version_no"),
        diagnosis=None,  # cifrato: esposto nel dettaglio tramite ORM
        icd10_code=row.get("icd10_code"),
        created_at=row["created_at"],
    )


def to_detail(detail: ReportDetail) -> ReportDetailOut:
    report = detail.report
    summary = ReportSummaryOut(
        id=report.id,
        patient_id=report.patient_id,
        encounter_id=report.encounter_id,
        kind=report.kind,
        status=report.status,
        template_id=report.template_id,
        current_version_id=report.current_version_id,
        chart_number=detail.patient.chart_number,
        patient_name=f"{detail.patient.last_name} {detail.patient.first_name}".strip(),
        sex=detail.patient.sex,
        birth_date=detail.patient.birth_date,
        version_no=detail.version.version_no if detail.version else None,
        diagnosis=detail.version.diagnosis_enc if detail.version else None,
        icd10_code=detail.version.icd10_code if detail.version else None,
        created_at=report.created_at,
        source_type=report.source_type,
        source_id=report.source_id,
    )
    return ReportDetailOut(
        report=summary,
        current_version=to_version(detail.version) if detail.version else None,
        versions=[to_version(item) for item in detail.versions],
        signature=to_signature(detail.signature) if detail.signature else None,
        artifact=to_artifact(detail.artifact) if detail.artifact else None,
    )


def to_template(template: ReportTemplate) -> ReportTemplateOut:
    try:
        schema = json.loads(template.schema_json)
    except ValueError:
        schema = {}
    variables = schema.get("variables") if isinstance(schema, dict) else None
    return ReportTemplateOut(
        id=template.id,
        code=template.code,
        name_key=template.name_key,
        specialty=template.specialty,
        kind=template.kind,
        active=template.active,
        variables=[
            TemplateVariableOut(**item)
            for item in (variables or [])
            if isinstance(item, dict) and item.get("key")
        ],
    )


def to_delivery(delivery: ReportDelivery) -> DeliveryOut:
    return DeliveryOut(
        id=delivery.id,
        report_id=delivery.report_id,
        report_version_id=delivery.report_version_id,
        channel=delivery.channel,
        recipient=delivery.recipient_enc,
        delivered_at=delivery.delivered_at,
        delivered_by=delivery.delivered_by,
        acknowledgement=delivery.acknowledgement,
    )


__all__ = [
    "AddendumRequest",
    "ArtifactOut",
    "DeliveryOut",
    "DeliveryRequest",
    "PreviewRequest",
    "ReasonRequest",
    "ReportCreateRequest",
    "ReportDetailOut",
    "ReportSummaryOut",
    "ReportTemplateOut",
    "ReportVersionOut",
    "ReportVersionPatchRequest",
    "ReportVersionRequest",
    "SignOut",
    "SignRequest",
    "SignatureOut",
    "VerificationOut",
    "to_artifact",
    "to_delivery",
    "to_detail",
    "to_signature",
    "to_summary",
    "to_template",
    "to_version",
]
