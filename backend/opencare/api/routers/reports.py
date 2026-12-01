# SPDX-License-Identifier: AGPL-3.0-or-later
"""Endpoint /reports (docs/04-api.md §6)."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Query, Request, Response, status

from opencare.api.deps import (
    client_info,
    get_report_service,
    request_id,
    require_permission,
)
from opencare.domain import enums
from opencare.schemas.common import Page
from opencare.schemas.reports import (
    AddendumRequest,
    DeliveryOut,
    DeliveryRequest,
    PreviewRequest,
    ReasonRequest,
    ReportCreateRequest,
    ReportDetailOut,
    ReportSummaryOut,
    ReportTemplateOut,
    ReportVersionOut,
    ReportVersionPatchRequest,
    ReportVersionRequest,
    SignOut,
    SignRequest,
    VerificationOut,
    to_artifact,
    to_delivery,
    to_detail,
    to_signature,
    to_summary,
    to_template,
    to_version,
)
from opencare.services.auth import Authentication
from opencare.services.reports import ReportService

router = APIRouter(prefix="/reports", tags=["reports"])


def _actor(request: Request, authentication: Authentication):
    ip, user_agent = client_info(request)
    return authentication.actor(ip=ip, user_agent=user_agent, request_id=request_id(request))


@router.get("", response_model=Page[ReportSummaryOut])
async def list_reports(
    patient_id: str | None = None,
    encounter_id: str | None = None,
    kind: str | None = Query(default=None, pattern="^[A-Z_]+$"),
    report_status: str | None = Query(default=None, alias="status"),
    created_from: datetime | None = None,
    created_to: datetime | None = None,
    cursor: str | None = None,
    limit: int = Query(default=25, ge=1, le=100),
    authentication: Authentication = Depends(require_permission("report.read")),
    service: ReportService = Depends(get_report_service),
) -> Page[ReportSummaryOut]:
    del authentication
    if kind is not None and kind not in enums.REPORT_KINDS:
        kind = "__invalid__"
    if report_status is not None and report_status not in enums.REPORT_STATUSES:
        report_status = "__invalid__"
    rows = await service.list_reports(
        patient_id=patient_id,
        encounter_id=encounter_id,
        kind=kind,
        status=report_status,
        from_ts=created_from,
        to_ts=created_to,
        cursor=cursor,
        limit=limit,
    )
    items = [to_summary(row) for row in rows]
    return Page[ReportSummaryOut](
        items=items,
        next_cursor=items[-1].id if len(items) == limit else None,
        has_more=len(items) == limit,
    )


@router.post("", response_model=ReportDetailOut, status_code=status.HTTP_201_CREATED)
async def create_report(
    payload: ReportCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("report.create")),
    service: ReportService = Depends(get_report_service),
) -> ReportDetailOut:
    detail = await service.create(actor=_actor(request, authentication), data=payload.model_dump())
    return to_detail(detail)


@router.get("/templates", response_model=list[ReportTemplateOut])
async def list_templates(
    authentication: Authentication = Depends(require_permission("report.read")),
    service: ReportService = Depends(get_report_service),
) -> list[ReportTemplateOut]:
    del authentication
    return [to_template(item) for item in await service.list_templates()]


@router.get("/templates/{template_id}", response_model=ReportTemplateOut)
async def get_template(
    template_id: str,
    authentication: Authentication = Depends(require_permission("report.read")),
    service: ReportService = Depends(get_report_service),
) -> ReportTemplateOut:
    del authentication
    return to_template(await service.template(template_id))


@router.post("/preview")
async def preview_report(
    payload: PreviewRequest,
    authentication: Authentication = Depends(require_permission("report.create")),
    service: ReportService = Depends(get_report_service),
) -> Response:
    del authentication
    data = await service.preview(data=payload.model_dump())
    return Response(
        content=data,
        media_type="application/pdf",
        headers={"Content-Disposition": 'inline; filename="anteprima-referto.pdf"'},
    )


@router.get("/{report_id}", response_model=ReportDetailOut)
async def get_report(
    report_id: str,
    request: Request,
    authentication: Authentication = Depends(require_permission("report.read")),
    service: ReportService = Depends(get_report_service),
) -> ReportDetailOut:
    detail = await service.detail(
        actor=_actor(request, authentication), report_id=report_id
    )
    return to_detail(detail)


@router.get("/{report_id}/versions", response_model=list[ReportVersionOut])
async def list_versions(
    report_id: str,
    authentication: Authentication = Depends(require_permission("report.read")),
    service: ReportService = Depends(get_report_service),
) -> list[ReportVersionOut]:
    del authentication
    return [to_version(item) for item in await service.versions(report_id)]


@router.post(
    "/{report_id}/versions",
    response_model=ReportVersionOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_version(
    report_id: str,
    payload: ReportVersionRequest,
    request: Request,
    authentication: Authentication = Depends(
        require_permission("report.version.edit")
    ),
    service: ReportService = Depends(get_report_service),
) -> ReportVersionOut:
    version = await service.new_version(
        actor=_actor(request, authentication),
        report_id=report_id,
        data=payload.model_dump(),
    )
    return to_version(version)


@router.get("/{report_id}/versions/{version_no}", response_model=ReportVersionOut)
async def get_version(
    report_id: str,
    version_no: int,
    authentication: Authentication = Depends(require_permission("report.read")),
    service: ReportService = Depends(get_report_service),
) -> ReportVersionOut:
    del authentication
    return to_version(await service.version(report_id, version_no))


@router.patch("/{report_id}/versions/{version_no}", response_model=ReportVersionOut)
async def patch_version(
    report_id: str,
    version_no: int,
    payload: ReportVersionPatchRequest,
    request: Request,
    authentication: Authentication = Depends(
        require_permission("report.version.edit")
    ),
    service: ReportService = Depends(get_report_service),
) -> ReportVersionOut:
    version = await service.patch_version(
        actor=_actor(request, authentication),
        report_id=report_id,
        version_no=version_no,
        data=payload.model_dump(exclude_unset=True),
    )
    return to_version(version)


@router.post("/{report_id}/versions/{version_no}/submit", response_model=ReportVersionOut)
async def submit_version(
    report_id: str,
    version_no: int,
    request: Request,
    authentication: Authentication = Depends(
        require_permission("report.version.submit")
    ),
    service: ReportService = Depends(get_report_service),
) -> ReportVersionOut:
    return to_version(
        await service.submit(
            actor=_actor(request, authentication),
            report_id=report_id,
            version_no=version_no,
        )
    )


@router.post("/{report_id}/versions/{version_no}/return", response_model=ReportVersionOut)
async def return_version(
    report_id: str,
    version_no: int,
    payload: ReasonRequest,
    request: Request,
    authentication: Authentication = Depends(
        require_permission("report.version.review")
    ),
    service: ReportService = Depends(get_report_service),
) -> ReportVersionOut:
    return to_version(
        await service.return_to_draft(
            actor=_actor(request, authentication),
            report_id=report_id,
            version_no=version_no,
            reason=payload.reason,
        )
    )


@router.post(
    "/{report_id}/versions/{version_no}/validate", response_model=ReportVersionOut
)
async def validate_version(
    report_id: str,
    version_no: int,
    request: Request,
    authentication: Authentication = Depends(
        require_permission("report.version.validate")
    ),
    service: ReportService = Depends(get_report_service),
) -> ReportVersionOut:
    return to_version(
        await service.validate(
            actor=_actor(request, authentication),
            report_id=report_id,
            version_no=version_no,
        )
    )


@router.post("/{report_id}/versions/{version_no}/sign", response_model=SignOut)
async def sign_version(
    report_id: str,
    version_no: int,
    payload: SignRequest,
    request: Request,
    authentication: Authentication = Depends(
        require_permission("report.version.sign")
    ),
    service: ReportService = Depends(get_report_service),
) -> SignOut:
    signature, artifact = await service.sign(
        actor=_actor(request, authentication),
        report_id=report_id,
        version_no=version_no,
        signature_method=payload.signature_method,
    )
    return SignOut(signature=to_signature(signature), artifact=to_artifact(artifact))


@router.post(
    "/{report_id}/versions/{version_no}/addendum",
    response_model=ReportVersionOut,
    status_code=status.HTTP_201_CREATED,
)
async def add_addendum(
    report_id: str,
    version_no: int,
    payload: AddendumRequest,
    request: Request,
    authentication: Authentication = Depends(
        require_permission("report.version.rectify")
    ),
    service: ReportService = Depends(get_report_service),
) -> ReportVersionOut:
    version = await service.addendum(
        actor=_actor(request, authentication),
        report_id=report_id,
        version_no=version_no,
        data=payload.model_dump(),
    )
    return to_version(version)


@router.post("/{report_id}/versions/{version_no}/cancel", response_model=ReportVersionOut)
async def cancel_version(
    report_id: str,
    version_no: int,
    payload: ReasonRequest,
    request: Request,
    authentication: Authentication = Depends(
        require_permission("report.version.cancel")
    ),
    service: ReportService = Depends(get_report_service),
) -> ReportVersionOut:
    return to_version(
        await service.cancel(
            actor=_actor(request, authentication),
            report_id=report_id,
            version_no=version_no,
            reason=payload.reason,
        )
    )


@router.get("/{report_id}/versions/{version_no}/pdf")
async def download_pdf(
    report_id: str,
    version_no: int,
    authentication: Authentication = Depends(require_permission("report.read")),
    service: ReportService = Depends(get_report_service),
) -> Response:
    del authentication
    data, artifact = await service.pdf(report_id, version_no)
    return Response(
        content=data,
        media_type="application/pdf",
        headers={
            "Content-Disposition": (
                f'attachment; filename="referto-{report_id}-v{version_no}.pdf"'
            ),
            "X-Document-SHA256": artifact.sha256,
        },
    )


@router.get("/{report_id}/versions/{version_no}/verify", response_model=VerificationOut)
async def verify_version(
    report_id: str,
    version_no: int,
    authentication: Authentication = Depends(require_permission("report.read")),
    service: ReportService = Depends(get_report_service),
) -> VerificationOut:
    del authentication
    return VerificationOut(**await service.verify(report_id, version_no))


@router.get("/{report_id}/deliveries", response_model=list[DeliveryOut])
async def list_deliveries(
    report_id: str,
    authentication: Authentication = Depends(require_permission("report.read")),
    service: ReportService = Depends(get_report_service),
) -> list[DeliveryOut]:
    del authentication
    return [to_delivery(item) for item in await service.deliveries(report_id)]


@router.post(
    "/{report_id}/deliveries",
    response_model=DeliveryOut,
    status_code=status.HTTP_201_CREATED,
)
async def deliver_report(
    report_id: str,
    payload: DeliveryRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("report.deliver")),
    service: ReportService = Depends(get_report_service),
) -> DeliveryOut:
    delivery = await service.deliver(
        actor=_actor(request, authentication),
        report_id=report_id,
        data=payload.model_dump(),
    )
    return to_delivery(delivery)
