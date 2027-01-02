# SPDX-License-Identifier: AGPL-3.0-or-later
"""Endpoint del reparto di radiologia.

La separazione dei permessi ricalca i ruoli reali del reparto:

* ``radiology.request`` — chi prescrive l'esame (PS, reparto, ambulatorio);
* ``radiology.work`` — chi accetta, pianifica ed esegue (tecnico di radiologia);
* ``radiology.report`` — chi referta e firma (radiologo);
* ``radiology.catalog.manage`` — chi governa il nomenclatore.
"""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Query, Request, Response

from opencare.api.deps import (
    client_info,
    get_radiology_service,
    request_id,
    require_permission,
)
from opencare.schemas.radiology import (
    AddendumRequest,
    ArriveRequest,
    CancelRequest,
    CompleteRequest,
    CriticalNotifyRequest,
    ExamCreateRequest,
    ExamOut,
    ExamUpdateRequest,
    OrthancImportRequest,
    OrthancStudyOut,
    PreviousReportOut,
    ReportDraftRequest,
    ReportOut,
    RequestCreateRequest,
    RequestDetailOut,
    RequestOut,
    ScheduleRequest,
    StartRequest,
    StatsOut,
    TemplateCreateRequest,
    TemplateOut,
    TemplateUpdateRequest,
    WorklistOut,
)
from opencare.services.auth import Authentication
from opencare.services.radiology import RadiologyService

router = APIRouter(prefix="/radiology", tags=["radiology"])


def _actor(request: Request, authentication: Authentication):
    ip, user_agent = client_info(request)
    return authentication.actor(
        ip=ip, user_agent=user_agent, request_id=request_id(request)
    )


def _statuses(value: str | None) -> list[str] | None:
    if not value:
        return None
    items = [item.strip().upper() for item in value.split(",") if item.strip()]
    return items or None


# -- catalogo -------------------------------------------------------------
@router.get("/exams", response_model=list[ExamOut])
async def list_exams(
    active_only: bool = Query(default=False),
    authentication: Authentication = Depends(require_permission("radiology.read")),
    service: RadiologyService = Depends(get_radiology_service),
) -> list[ExamOut]:
    del authentication
    rows = await service.list_exams(active_only=active_only)
    return [ExamOut(**row) for row in rows]


@router.post("/exams", response_model=ExamOut, status_code=201)
async def create_exam(
    payload: ExamCreateRequest,
    request: Request,
    authentication: Authentication = Depends(
        require_permission("radiology.catalog.manage")
    ),
    service: RadiologyService = Depends(get_radiology_service),
) -> ExamOut:
    row = await service.create_exam(
        actor=_actor(request, authentication),
        data=payload.model_dump(exclude_none=True),
    )
    return ExamOut(**row)


@router.patch("/exams/{exam_id}", response_model=ExamOut)
async def update_exam(
    exam_id: str,
    payload: ExamUpdateRequest,
    request: Request,
    authentication: Authentication = Depends(
        require_permission("radiology.catalog.manage")
    ),
    service: RadiologyService = Depends(get_radiology_service),
) -> ExamOut:
    row = await service.update_exam(
        actor=_actor(request, authentication),
        exam_id=exam_id,
        data=payload.model_dump(exclude_unset=True),
    )
    return ExamOut(**row)


# -- modelli di referto ---------------------------------------------------
@router.get("/report-templates", response_model=list[TemplateOut])
async def list_report_templates(
    modality: str | None = Query(default=None),
    authentication: Authentication = Depends(require_permission("radiology.read")),
    service: RadiologyService = Depends(get_radiology_service),
) -> list[TemplateOut]:
    del authentication
    rows = await service.list_report_templates(modality=modality)
    return [TemplateOut(**row) for row in rows]


@router.post("/report-templates", response_model=TemplateOut, status_code=201)
async def create_report_template(
    payload: TemplateCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("radiology.report")),
    service: RadiologyService = Depends(get_radiology_service),
) -> TemplateOut:
    row = await service.create_report_template(
        actor=_actor(request, authentication),
        data=payload.model_dump(exclude_none=True),
    )
    return TemplateOut(**row)


@router.patch("/report-templates/{template_id}", response_model=TemplateOut)
async def update_report_template(
    template_id: str,
    payload: TemplateUpdateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("radiology.report")),
    service: RadiologyService = Depends(get_radiology_service),
) -> TemplateOut:
    row = await service.update_report_template(
        actor=_actor(request, authentication),
        template_id=template_id,
        data=payload.model_dump(exclude_unset=True),
    )
    return TemplateOut(**row)


@router.delete("/report-templates/{template_id}", status_code=204)
async def delete_report_template(
    template_id: str,
    request: Request,
    authentication: Authentication = Depends(require_permission("radiology.report")),
    service: RadiologyService = Depends(get_radiology_service),
) -> Response:
    await service.delete_report_template(
        actor=_actor(request, authentication), template_id=template_id
    )
    return Response(status_code=204)


# -- richieste ------------------------------------------------------------
@router.get("/requests", response_model=list[RequestOut])
async def list_requests(
    status: str | None = Query(default=None, description="Uno o più stati separati da virgola"),
    priority: str | None = Query(default=None),
    patient_id: str | None = Query(default=None),
    encounter_id: str | None = Query(default=None),
    er_access_id: str | None = Query(default=None),
    modality: str | None = Query(default=None),
    origin: str | None = Query(default=None, pattern="^(ER|WARD|OUTPATIENT)$"),
    date_from: datetime | None = Query(default=None),
    date_to: datetime | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    authentication: Authentication = Depends(require_permission("radiology.read")),
    service: RadiologyService = Depends(get_radiology_service),
) -> list[RequestOut]:
    del authentication
    rows = await service.list_requests(
        status=_statuses(status),
        priority=priority,
        patient_id=patient_id,
        encounter_id=encounter_id,
        er_access_id=er_access_id,
        modality=modality,
        origin=origin,
        date_from=date_from,
        date_to=date_to,
        limit=limit,
    )
    return [RequestOut(**row) for row in rows]


@router.post("/requests", response_model=RequestOut, status_code=201)
async def create_request(
    payload: RequestCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("radiology.request")),
    service: RadiologyService = Depends(get_radiology_service),
) -> RequestOut:
    row = await service.create_request(
        actor=_actor(request, authentication),
        data=payload.model_dump(exclude_none=True),
    )
    return RequestOut(**row)


@router.get("/requests/{request_id}", response_model=RequestDetailOut)
async def request_detail(
    request_id: str,
    authentication: Authentication = Depends(require_permission("radiology.read")),
    service: RadiologyService = Depends(get_radiology_service),
) -> RequestDetailOut:
    del authentication
    return RequestDetailOut(**await service.request_detail(request_id))


@router.post("/requests/{request_id}/schedule", response_model=RequestOut)
async def schedule_request(
    request_id: str,
    payload: ScheduleRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("radiology.work")),
    service: RadiologyService = Depends(get_radiology_service),
) -> RequestOut:
    row = await service.schedule(
        actor=_actor(request, authentication),
        request_id=request_id,
        data=payload.model_dump(exclude_none=True),
    )
    return RequestOut(**row)


@router.post("/requests/{request_id}/arrive", response_model=RequestOut)
async def arrive_request(
    request_id: str,
    payload: ArriveRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("radiology.work")),
    service: RadiologyService = Depends(get_radiology_service),
) -> RequestOut:
    row = await service.arrive(
        actor=_actor(request, authentication),
        request_id=request_id,
        data=payload.model_dump(exclude_none=True),
    )
    return RequestOut(**row)


@router.post("/requests/{request_id}/start", response_model=RequestOut)
async def start_request(
    request_id: str,
    payload: StartRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("radiology.work")),
    service: RadiologyService = Depends(get_radiology_service),
) -> RequestOut:
    row = await service.start(
        actor=_actor(request, authentication),
        request_id=request_id,
        data=payload.model_dump(exclude_none=True),
    )
    return RequestOut(**row)


@router.post("/requests/{request_id}/complete", response_model=RequestOut)
async def complete_request(
    request_id: str,
    payload: CompleteRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("radiology.work")),
    service: RadiologyService = Depends(get_radiology_service),
) -> RequestOut:
    row = await service.complete(
        actor=_actor(request, authentication),
        request_id=request_id,
        data=payload.model_dump(exclude_none=True),
    )
    return RequestOut(**row)


@router.post("/requests/{request_id}/cancel", response_model=RequestOut)
async def cancel_request(
    request_id: str,
    payload: CancelRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("radiology.request")),
    service: RadiologyService = Depends(get_radiology_service),
) -> RequestOut:
    row = await service.cancel(
        actor=_actor(request, authentication),
        request_id=request_id,
        data=payload.model_dump(),
    )
    return RequestOut(**row)


@router.get("/worklist", response_model=WorklistOut)
async def worklist(
    date: str | None = Query(default=None, description="Giorno in formato ISO (YYYY-MM-DD)"),
    modality: str | None = Query(default=None),
    authentication: Authentication = Depends(require_permission("radiology.read")),
    service: RadiologyService = Depends(get_radiology_service),
) -> WorklistOut:
    del authentication
    return WorklistOut(**await service.worklist(date=date, modality=modality))


@router.get("/awaiting-report", response_model=list[RequestOut])
async def awaiting_report(
    authentication: Authentication = Depends(require_permission("radiology.report")),
    service: RadiologyService = Depends(get_radiology_service),
) -> list[RequestOut]:
    del authentication
    rows = await service.awaiting_report()
    return [RequestOut(**row) for row in rows]


@router.get("/patients/{patient_id}", response_model=list[RequestOut])
async def patient_history(
    patient_id: str,
    authentication: Authentication = Depends(require_permission("radiology.read")),
    service: RadiologyService = Depends(get_radiology_service),
) -> list[RequestOut]:
    del authentication
    rows = await service.list_requests(patient_id=patient_id, limit=200)
    return [RequestOut(**row) for row in rows]


@router.get("/requests/{request_id}/previous-reports", response_model=list[PreviousReportOut])
async def previous_reports(
    request_id: str,
    authentication: Authentication = Depends(require_permission("radiology.report")),
    service: RadiologyService = Depends(get_radiology_service),
) -> list[PreviousReportOut]:
    del authentication
    return [
        PreviousReportOut(**row) for row in await service.previous_reports(request_id)
    ]


# -- refertazione ---------------------------------------------------------
@router.post("/studies/{study_id}/claim", response_model=RequestOut)
async def claim_study(
    study_id: str,
    request: Request,
    authentication: Authentication = Depends(require_permission("radiology.report")),
    service: RadiologyService = Depends(get_radiology_service),
) -> RequestOut:
    row = await service.claim(actor=_actor(request, authentication), study_id=study_id)
    return RequestOut(**row)


@router.post("/studies/{study_id}/release", response_model=RequestOut)
async def release_study(
    study_id: str,
    request: Request,
    authentication: Authentication = Depends(require_permission("radiology.report")),
    service: RadiologyService = Depends(get_radiology_service),
) -> RequestOut:
    row = await service.release(actor=_actor(request, authentication), study_id=study_id)
    return RequestOut(**row)


@router.post("/studies/{study_id}/report", response_model=ReportOut)
async def save_report(
    study_id: str,
    payload: ReportDraftRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("radiology.report")),
    service: RadiologyService = Depends(get_radiology_service),
) -> ReportOut:
    row = await service.save_report(
        actor=_actor(request, authentication),
        study_id=study_id,
        data=payload.model_dump(exclude_none=True),
    )
    return ReportOut(**row)


@router.post("/studies/{study_id}/sign", response_model=ReportOut)
async def sign_report(
    study_id: str,
    request: Request,
    authentication: Authentication = Depends(require_permission("radiology.report")),
    service: RadiologyService = Depends(get_radiology_service),
) -> ReportOut:
    row = await service.sign_report(
        actor=_actor(request, authentication), study_id=study_id
    )
    return ReportOut(**row)


@router.post("/studies/{study_id}/addendum", response_model=ReportOut)
async def add_addendum(
    study_id: str,
    payload: AddendumRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("radiology.report")),
    service: RadiologyService = Depends(get_radiology_service),
) -> ReportOut:
    row = await service.add_addendum(
        actor=_actor(request, authentication),
        study_id=study_id,
        data=payload.model_dump(),
    )
    return ReportOut(**row)


@router.post("/studies/{study_id}/critical-notify", response_model=ReportOut)
async def notify_critical(
    study_id: str,
    payload: CriticalNotifyRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("radiology.report")),
    service: RadiologyService = Depends(get_radiology_service),
) -> ReportOut:
    row = await service.notify_critical(
        actor=_actor(request, authentication),
        study_id=study_id,
        data=payload.model_dump(exclude_none=True),
    )
    return ReportOut(**row)


# -- Orthanc (server DICOM) ------------------------------------------------
@router.get("/orthanc/studies", response_model=list[OrthancStudyOut])
async def orthanc_studies(
    limit: int = Query(default=200, ge=1, le=500),
    authentication: Authentication = Depends(require_permission("radiology.read")),
    service: RadiologyService = Depends(get_radiology_service),
) -> list[OrthancStudyOut]:
    del authentication
    rows = await service.list_orthanc_studies(limit=limit)
    return [OrthancStudyOut(**row) for row in rows]


@router.get("/orthanc/studies/{orthanc_id}/preview")
async def orthanc_preview(
    orthanc_id: str,
    authentication: Authentication = Depends(require_permission("radiology.read")),
    service: RadiologyService = Depends(get_radiology_service),
) -> Response:
    del authentication
    content = await service.orthanc_preview(orthanc_id)
    return Response(content=content, media_type="image/png")


@router.post("/orthanc/import", response_model=RequestOut, status_code=201)
async def orthanc_import(
    payload: OrthancImportRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("radiology.work")),
    service: RadiologyService = Depends(get_radiology_service),
) -> RequestOut:
    row = await service.import_orthanc_study(
        actor=_actor(request, authentication),
        data=payload.model_dump(),
    )
    return RequestOut(**row)


# -- statistiche ----------------------------------------------------------
@router.get("/stats", response_model=StatsOut)
async def stats(
    date_from: datetime | None = Query(default=None),
    date_to: datetime | None = Query(default=None),
    authentication: Authentication = Depends(require_permission("radiology.read")),
    service: RadiologyService = Depends(get_radiology_service),
) -> StatsOut:
    del authentication
    return StatsOut(**await service.stats(date_from=date_from, date_to=date_to))
