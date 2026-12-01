# SPDX-License-Identifier: AGPL-3.0-or-later
"""Endpoint /documents e /document-templates (docs/04-api.md §7)."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Query, Request, Response, status

from opencare.api.deps import (
    client_info,
    get_document_service,
    request_id,
    require_permission,
)
from opencare.domain import enums
from opencare.schemas.common import Page
from opencare.schemas.documents import (
    CaptureOut,
    DocumentCancelRequest,
    DocumentCreateRequest,
    DocumentDetailOut,
    DocumentSignOut,
    DocumentSignRequest,
    DocumentSummaryOut,
    DocumentTemplateCreateRequest,
    DocumentTemplateOut,
    DocumentVersionOut,
    DocumentVersionRequest,
    SignatureCaptureRequest,
    TemplatePreviewRequest,
    TemplateVersionOut,
    TemplateVersionRequest,
    to_artifact,
    to_capture,
    to_detail,
    to_document_version,
    to_signature,
    to_summary,
    to_template,
    to_template_version,
)
from opencare.services.auth import Authentication
from opencare.services.documents import DocumentService

router = APIRouter(prefix="/documents", tags=["documents"])
templates_router = APIRouter(prefix="/document-templates", tags=["document-templates"])


def _actor(request: Request, authentication: Authentication):
    ip, user_agent = client_info(request)
    return authentication.actor(ip=ip, user_agent=user_agent, request_id=request_id(request))


@router.get("", response_model=Page[DocumentSummaryOut])
async def list_documents(
    patient_id: str | None = None,
    encounter_id: str | None = None,
    kind: str | None = Query(default=None, pattern="^[A-Z_]+$"),
    document_status: str | None = Query(default=None, alias="status"),
    protocol: str | None = None,
    created_from: datetime | None = None,
    created_to: datetime | None = None,
    cursor: str | None = None,
    limit: int = Query(default=25, ge=1, le=100),
    authentication: Authentication = Depends(require_permission("document.read")),
    service: DocumentService = Depends(get_document_service),
) -> Page[DocumentSummaryOut]:
    del authentication
    if kind is not None and kind not in enums.DOCUMENT_KINDS:
        kind = "__invalid__"
    if document_status is not None and document_status not in enums.DOCUMENT_STATUSES:
        document_status = "__invalid__"
    rows = await service.list_documents(
        patient_id=patient_id,
        encounter_id=encounter_id,
        kind=kind,
        status=document_status,
        protocol=protocol,
        from_ts=created_from,
        to_ts=created_to,
        cursor=cursor,
        limit=limit,
    )
    items = [to_summary(row) for row in rows]
    return Page[DocumentSummaryOut](
        items=items,
        next_cursor=items[-1].id if len(items) == limit else None,
        has_more=len(items) == limit,
    )


@router.post("", response_model=DocumentDetailOut, status_code=status.HTTP_201_CREATED)
async def create_document(
    payload: DocumentCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("document.create")),
    service: DocumentService = Depends(get_document_service),
) -> DocumentDetailOut:
    detail = await service.create(actor=_actor(request, authentication), data=payload.model_dump())
    return to_detail(detail)


@router.get("/catalog")
async def document_catalog(
    authentication: Authentication = Depends(require_permission("document.read")),
    service: DocumentService = Depends(get_document_service),
) -> list[dict[str, str]]:
    del authentication
    return service.catalog()


@router.get("/{document_id}", response_model=DocumentDetailOut)
async def get_document(
    document_id: str,
    request: Request,
    authentication: Authentication = Depends(require_permission("document.read")),
    service: DocumentService = Depends(get_document_service),
) -> DocumentDetailOut:
    detail = await service.detail(
        actor=_actor(request, authentication), document_id=document_id
    )
    return to_detail(detail)


@router.get("/{document_id}/versions", response_model=list[DocumentVersionOut])
async def list_versions(
    document_id: str,
    authentication: Authentication = Depends(require_permission("document.read")),
    service: DocumentService = Depends(get_document_service),
) -> list[DocumentVersionOut]:
    del authentication
    return [to_document_version(item) for item in await service.versions(document_id)]


@router.post(
    "/{document_id}/versions",
    response_model=DocumentVersionOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_version(
    document_id: str,
    payload: DocumentVersionRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("document.edit")),
    service: DocumentService = Depends(get_document_service),
) -> DocumentVersionOut:
    version = await service.new_version(
        actor=_actor(request, authentication),
        document_id=document_id,
        data=payload.model_dump(),
    )
    return to_document_version(version)


@router.post("/{document_id}/issue", response_model=DocumentDetailOut)
async def issue_document(
    document_id: str,
    request: Request,
    authentication: Authentication = Depends(require_permission("document.issue")),
    service: DocumentService = Depends(get_document_service),
) -> DocumentDetailOut:
    detail = await service.issue(
        actor=_actor(request, authentication), document_id=document_id
    )
    return to_detail(detail)


@router.post("/{document_id}/sign", response_model=DocumentSignOut)
async def sign_document(
    document_id: str,
    payload: DocumentSignRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("document.sign")),
    service: DocumentService = Depends(get_document_service),
) -> DocumentSignOut:
    signature, artifact = await service.sign(
        actor=_actor(request, authentication),
        document_id=document_id,
        signature_method=payload.signature_method,
        capture_id=payload.capture_id,
    )
    return DocumentSignOut(
        signature=to_signature(signature), artifact=to_artifact(artifact)
    )


@router.post("/{document_id}/cancel", response_model=DocumentVersionOut)
async def cancel_document(
    document_id: str,
    payload: DocumentCancelRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("document.cancel")),
    service: DocumentService = Depends(get_document_service),
) -> DocumentVersionOut:
    version = await service.cancel(
        actor=_actor(request, authentication),
        document_id=document_id,
        reason=payload.reason,
    )
    return to_document_version(version)


@router.get("/{document_id}/pdf")
async def download_pdf(
    document_id: str,
    version_no: int | None = Query(default=None, ge=1),
    authentication: Authentication = Depends(require_permission("document.read")),
    service: DocumentService = Depends(get_document_service),
) -> Response:
    del authentication
    data, artifact = await service.pdf(document_id, version_no)
    return Response(
        content=data,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="documento-{document_id}.pdf"',
            "X-Document-SHA256": artifact.sha256,
        },
    )


@router.post(
    "/{document_id}/signature-capture",
    response_model=CaptureOut,
    status_code=status.HTTP_201_CREATED,
)
async def capture_signature(
    document_id: str,
    payload: SignatureCaptureRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("document.sign")),
    service: DocumentService = Depends(get_document_service),
) -> CaptureOut:
    capture = await service.capture_signature(
        actor=_actor(request, authentication),
        document_id=document_id,
        data=payload.model_dump(),
    )
    return to_capture(capture)


@templates_router.get("", response_model=list[DocumentTemplateOut])
async def list_templates(
    authentication: Authentication = Depends(require_permission("admin.templates.read")),
    service: DocumentService = Depends(get_document_service),
) -> list[DocumentTemplateOut]:
    del authentication
    return [
        to_template(template, versions)
        for template, versions in await service.list_templates()
    ]


@templates_router.post(
    "", response_model=DocumentTemplateOut, status_code=status.HTTP_201_CREATED
)
async def create_template(
    payload: DocumentTemplateCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("admin.templates.write")),
    service: DocumentService = Depends(get_document_service),
) -> DocumentTemplateOut:
    template = await service.create_template(
        actor=_actor(request, authentication), data=payload.model_dump()
    )
    return to_template(template, [])


@templates_router.get("/variables")
async def template_variables(
    authentication: Authentication = Depends(require_permission("admin.templates.read")),
    service: DocumentService = Depends(get_document_service),
) -> list[dict[str, str]]:
    del authentication
    return await service.variables()


@templates_router.post(
    "/{template_id}/versions",
    response_model=TemplateVersionOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_template_version(
    template_id: str,
    payload: TemplateVersionRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("admin.templates.write")),
    service: DocumentService = Depends(get_document_service),
) -> TemplateVersionOut:
    version = await service.add_template_version(
        actor=_actor(request, authentication),
        template_id=template_id,
        data=payload.model_dump(),
    )
    return to_template_version(version)


@templates_router.post(
    "/{template_id}/versions/{version_no}/publish",
    response_model=TemplateVersionOut,
)
async def publish_template_version(
    template_id: str,
    version_no: int,
    request: Request,
    authentication: Authentication = Depends(require_permission("admin.templates.write")),
    service: DocumentService = Depends(get_document_service),
) -> TemplateVersionOut:
    version = await service.publish_template_version(
        actor=_actor(request, authentication),
        template_id=template_id,
        version_no=version_no,
    )
    return to_template_version(version)


@templates_router.post("/{template_id}/preview")
async def preview_template(
    template_id: str,
    payload: TemplatePreviewRequest,
    authentication: Authentication = Depends(require_permission("admin.templates.write")),
    service: DocumentService = Depends(get_document_service),
) -> Response:
    del authentication
    html = await service.preview_template(
        template_id=template_id,
        data=payload.data,
        version_no=payload.version_no,
    )
    return Response(content=html, media_type="text/html; charset=utf-8")
