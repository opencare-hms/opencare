# SPDX-License-Identifier: AGPL-3.0-or-later
"""Schemi HTTP di documenti e modulistica (docs/04 §7)."""

from __future__ import annotations

import json
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from opencare.db.models import (
    DocumentArtifact,
    DocumentSignature,
    DocumentTemplateVersion,
    DocumentVersion,
    SignatureCapture,
)
from opencare.schemas.common import UtcDatetime
from opencare.services.documents import DocumentDetail


class DocumentTemplateCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=3, max_length=64)
    name_key: str | None = None
    category: str = "CLINICAL"
    language: str = "it"
    active: bool = True


class TemplateVersionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    body_jinja: str = Field(min_length=20)
    variables: list[dict[str, Any]] = Field(default_factory=list)
    header_html: str | None = None
    footer_html: str | None = None
    logo_path: str | None = None


class TemplatePreviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version_no: int | None = Field(default=None, ge=1)
    data: dict[str, Any] = Field(default_factory=dict)


class DocumentCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    patient_id: str = Field(min_length=1)
    template_id: str | None = None
    template_code: str | None = None
    template_version_id: str | None = None
    kind: str = "OTHER"
    encounter_id: str | None = None
    er_access_id: str | None = None
    data: dict[str, Any] = Field(default_factory=dict)


class DocumentVersionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    data: dict[str, Any] = Field(default_factory=dict)
    reason: str | None = None


class DocumentSignRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    signature_method: str = "SIMPLE"
    capture_id: str | None = None


class DocumentCancelRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(min_length=1, max_length=1000)


class SignatureCaptureRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    image_base64: str = Field(min_length=20)
    device_info: str | None = Field(default=None, max_length=160)


class TemplateVersionOut(BaseModel):
    id: str
    template_id: str
    version_no: int
    published: bool
    body_jinja: str
    variables: list[dict[str, Any]] = Field(default_factory=list)
    header_html: str | None
    footer_html: str | None
    logo_path: str | None
    created_at: UtcDatetime
    created_by: str


class DocumentTemplateOut(BaseModel):
    id: str
    code: str
    name_key: str
    category: str
    language: str
    active: bool
    current_version_id: str | None
    versions: list[TemplateVersionOut] = Field(default_factory=list)


class DocumentSummaryOut(BaseModel):
    id: str
    patient_id: str
    encounter_id: str | None
    er_access_id: str | None
    kind: str
    status: str
    protocol_number: str | None
    template_version_id: str
    current_version_id: str | None
    chart_number: str
    patient_name: str
    version_no: int | None
    created_at: UtcDatetime


class DocumentVersionOut(BaseModel):
    id: str
    document_id: str
    version_no: int
    status: str
    rendered_html: str
    data: dict[str, Any]
    body_hash: str
    rectification_reason: str | None
    author_id: str
    created_at: UtcDatetime


class DocumentSignatureOut(BaseModel):
    id: str
    signature_method: str
    signer_id: str
    signer_role: str | None
    document_hash: str
    hash_algorithm: str
    signed_at: UtcDatetime
    capture_id: str | None


class DocumentArtifactOut(BaseModel):
    id: str
    kind: str
    sha256: str
    size_bytes: int
    storage_path: str
    generated_at: UtcDatetime
    renderer: str


class DocumentDetailOut(BaseModel):
    document: DocumentSummaryOut
    current_version: DocumentVersionOut | None
    versions: list[DocumentVersionOut]
    template_version: TemplateVersionOut | None
    signature: DocumentSignatureOut | None
    artifact: DocumentArtifactOut | None


class CaptureOut(BaseModel):
    id: str
    patient_id: str
    image_path: str
    sha256: str
    device_info: str | None
    captured_at: UtcDatetime
    captured_by: str


class DocumentSignOut(BaseModel):
    signature: DocumentSignatureOut
    artifact: DocumentArtifactOut


def _variables(version: DocumentTemplateVersion) -> list[dict[str, Any]]:
    try:
        schema = json.loads(version.variables_schema_json or "{}")
    except ValueError:
        return []
    raw = schema.get("variables") if isinstance(schema, dict) else None
    return [item for item in (raw or []) if isinstance(item, dict) and item.get("key")]


def _data(version: DocumentVersion) -> dict[str, Any]:
    raw = version.data_json_enc
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
    except ValueError:
        return {"text": raw}
    return parsed if isinstance(parsed, dict) else {"text": raw}


def to_template_version(version: DocumentTemplateVersion) -> TemplateVersionOut:
    return TemplateVersionOut(
        id=version.id,
        template_id=version.template_id,
        version_no=version.version_no,
        published=version.published,
        body_jinja=version.body_jinja,
        variables=_variables(version),
        header_html=version.header_html,
        footer_html=version.footer_html,
        logo_path=version.logo_path,
        created_at=version.created_at,
        created_by=version.created_by,
    )


def to_template(template, versions: list[DocumentTemplateVersion]) -> DocumentTemplateOut:
    return DocumentTemplateOut(
        id=template.id,
        code=template.code,
        name_key=template.name_key,
        category=template.category,
        language=template.language,
        active=template.active,
        current_version_id=template.current_version_id,
        versions=[to_template_version(item) for item in versions],
    )


def to_document_version(version: DocumentVersion) -> DocumentVersionOut:
    return DocumentVersionOut(
        id=version.id,
        document_id=version.document_id,
        version_no=version.version_no,
        status=version.status,
        rendered_html=version.rendered_html_enc,
        data=_data(version),
        body_hash=version.body_hash,
        rectification_reason=version.rectification_reason_enc,
        author_id=version.author_id,
        created_at=version.created_at,
    )


def to_signature(signature: DocumentSignature) -> DocumentSignatureOut:
    return DocumentSignatureOut(
        id=signature.id,
        signature_method=signature.signature_method,
        signer_id=signature.signer_id,
        signer_role=signature.signer_role,
        document_hash=signature.document_hash,
        hash_algorithm=signature.hash_algorithm,
        signed_at=signature.signed_at,
        capture_id=signature.capture_id,
    )


def to_artifact(artifact: DocumentArtifact) -> DocumentArtifactOut:
    return DocumentArtifactOut(
        id=artifact.id,
        kind=artifact.kind,
        sha256=artifact.sha256,
        size_bytes=artifact.size_bytes,
        storage_path=artifact.storage_path,
        generated_at=artifact.generated_at,
        renderer=artifact.renderer,
    )


def to_capture(capture: SignatureCapture) -> CaptureOut:
    return CaptureOut(
        id=capture.id,
        patient_id=capture.patient_id,
        image_path=capture.image_path,
        sha256=capture.sha256,
        device_info=capture.device_info,
        captured_at=capture.captured_at,
        captured_by=capture.captured_by,
    )


def to_summary(row: dict[str, Any]) -> DocumentSummaryOut:
    return DocumentSummaryOut(
        id=row["id"],
        patient_id=row["patient_id"],
        encounter_id=row.get("encounter_id"),
        er_access_id=row.get("er_access_id"),
        kind=row["kind"],
        status=row["status"],
        protocol_number=row.get("protocol_number"),
        template_version_id=row["template_version_id"],
        current_version_id=row.get("current_version_id"),
        chart_number=row["chart_number"],
        patient_name=f"{row['last_name']} {row['first_name']}".strip(),
        version_no=row.get("version_no"),
        created_at=row["created_at"],
    )


def to_detail(detail: DocumentDetail) -> DocumentDetailOut:
    document = detail.document
    summary = DocumentSummaryOut(
        id=document.id,
        patient_id=document.patient_id,
        encounter_id=document.encounter_id,
        er_access_id=document.er_access_id,
        kind=document.kind,
        status=document.status,
        protocol_number=document.protocol_number,
        template_version_id=document.template_version_id,
        current_version_id=document.current_version_id,
        chart_number=detail.patient.chart_number,
        patient_name=f"{detail.patient.last_name} {detail.patient.first_name}".strip(),
        version_no=detail.version.version_no if detail.version else None,
        created_at=document.created_at,
    )
    return DocumentDetailOut(
        document=summary,
        current_version=to_document_version(detail.version) if detail.version else None,
        versions=[to_document_version(item) for item in detail.versions],
        template_version=to_template_version(detail.template_version)
        if detail.template_version
        else None,
        signature=to_signature(detail.signature) if detail.signature else None,
        artifact=to_artifact(detail.artifact) if detail.artifact else None,
    )


__all__ = [
    "CaptureOut",
    "DocumentCancelRequest",
    "DocumentCreateRequest",
    "DocumentDetailOut",
    "DocumentSignOut",
    "DocumentSignRequest",
    "DocumentSummaryOut",
    "DocumentTemplateCreateRequest",
    "DocumentTemplateOut",
    "DocumentVersionOut",
    "DocumentVersionRequest",
    "SignatureCaptureRequest",
    "TemplatePreviewRequest",
    "TemplateVersionOut",
    "TemplateVersionRequest",
    "to_artifact",
    "to_capture",
    "to_detail",
    "to_document_version",
    "to_signature",
    "to_summary",
    "to_template",
    "to_template_version",
]
