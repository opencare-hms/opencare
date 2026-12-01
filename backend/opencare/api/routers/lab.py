# SPDX-License-Identifier: AGPL-3.0-or-later
"""Endpoint di laboratorio e diagnostica (docs/04 §11)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request

from opencare.api.deps import (
    client_info,
    get_lab_service,
    request_id,
    require_permission,
)
from opencare.schemas.lab import (
    AttachmentCreateRequest,
    AttachmentOut,
    CancelRequest,
    CollectRequest,
    ImagingStudyCreateRequest,
    ImagingStudyOut,
    LabTestCreateRequest,
    LabTestOut,
    LabTestUpdateRequest,
    RangeCreateRequest,
    RangeOut,
    RequestCreateRequest,
    RequestOut,
    ResultsRequest,
    SeriesPointOut,
    StudyDetailOut,
    WorklistItemOut,
)
from opencare.services.auth import Authentication
from opencare.services.lab import LabService

router = APIRouter(prefix="/lab", tags=["laboratory"])
imaging_router = APIRouter(prefix="/imaging", tags=["imaging"])


def _actor(request: Request, authentication: Authentication):
    ip, user_agent = client_info(request)
    return authentication.actor(ip=ip, user_agent=user_agent, request_id=request_id(request))


@router.get("/tests", response_model=list[LabTestOut])
async def list_tests(
    authentication: Authentication = Depends(require_permission("lab.read")),
    service: LabService = Depends(get_lab_service),
) -> list[LabTestOut]:
    del authentication
    return [LabTestOut.model_validate(row) for row in await service.list_tests()]


@router.post("/tests", response_model=LabTestOut, status_code=201)
async def create_test(
    payload: LabTestCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("lab.catalog.manage")),
    service: LabService = Depends(get_lab_service),
) -> LabTestOut:
    row = await service.create_test(
        actor=_actor(request, authentication), data=payload.model_dump()
    )
    return LabTestOut.model_validate(row)


@router.patch("/tests/{test_id}", response_model=LabTestOut)
async def update_test(
    test_id: str,
    payload: LabTestUpdateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("lab.catalog.manage")),
    service: LabService = Depends(get_lab_service),
) -> LabTestOut:
    row = await service.update_test(
        actor=_actor(request, authentication),
        test_id=test_id,
        data=payload.model_dump(exclude_none=True),
    )
    return LabTestOut.model_validate(row)


@router.get("/tests/{test_id}/ranges", response_model=list[RangeOut])
async def list_ranges(
    test_id: str,
    authentication: Authentication = Depends(require_permission("lab.read")),
    service: LabService = Depends(get_lab_service),
) -> list[RangeOut]:
    del authentication
    return [
        RangeOut.model_validate(row) for row in await service.ranges(test_id)
    ]


@router.post("/tests/{test_id}/ranges", response_model=RangeOut, status_code=201)
async def create_range(
    test_id: str,
    payload: RangeCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("lab.catalog.manage")),
    service: LabService = Depends(get_lab_service),
) -> RangeOut:
    row = await service.add_range(
        actor=_actor(request, authentication),
        test_id=test_id,
        data=payload.model_dump(exclude_none=True),
    )
    return RangeOut.model_validate(row)


@router.get("/requests", response_model=list[WorklistItemOut])
async def worklist(
    kind: str | None = Query(default=None),
    status: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    authentication: Authentication = Depends(require_permission("lab.read")),
    service: LabService = Depends(get_lab_service),
) -> list[WorklistItemOut]:
    del authentication
    rows = await service.worklist(kind=kind, status=status, limit=limit)
    return [WorklistItemOut(**row) for row in rows]


@router.post("/requests", response_model=RequestOut, status_code=201)
async def create_request(
    payload: RequestCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("lab.request.create")),
    service: LabService = Depends(get_lab_service),
) -> RequestOut:
    view = await service.create_request(
        actor=_actor(request, authentication), data=payload.model_dump()
    )
    return RequestOut(**view)


@router.get("/requests/{request_id}", response_model=RequestOut)
async def request_detail(
    request_id: str,
    authentication: Authentication = Depends(require_permission("lab.read")),
    service: LabService = Depends(get_lab_service),
) -> RequestOut:
    del authentication
    return RequestOut(**await service.request_detail(request_id))


@router.post("/requests/{request_id}/accept", response_model=RequestOut)
async def accept_request(
    request_id: str,
    request: Request,
    authentication: Authentication = Depends(require_permission("lab.work")),
    service: LabService = Depends(get_lab_service),
) -> RequestOut:
    view = await service.accept(
        actor=_actor(request, authentication), request_id=request_id
    )
    return RequestOut(**view)


@router.post("/requests/{request_id}/collect", response_model=RequestOut)
async def collect_request(
    request_id: str,
    payload: CollectRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("lab.work")),
    service: LabService = Depends(get_lab_service),
) -> RequestOut:
    view = await service.collect(
        actor=_actor(request, authentication),
        request_id=request_id,
        data=payload.model_dump(exclude_none=True),
    )
    return RequestOut(**view)


@router.post("/requests/{request_id}/results", response_model=RequestOut)
async def enter_results(
    request_id: str,
    payload: ResultsRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("lab.result.enter")),
    service: LabService = Depends(get_lab_service),
) -> RequestOut:
    view = await service.enter_results(
        actor=_actor(request, authentication),
        request_id=request_id,
        data=payload.model_dump(),
    )
    return RequestOut(**view)


@router.post("/requests/{request_id}/validate", response_model=RequestOut)
async def validate_request(
    request_id: str,
    request: Request,
    authentication: Authentication = Depends(
        require_permission("lab.result.validate")
    ),
    service: LabService = Depends(get_lab_service),
) -> RequestOut:
    view = await service.validate(
        actor=_actor(request, authentication), request_id=request_id
    )
    return RequestOut(**view)


@router.post("/requests/{request_id}/cancel", response_model=RequestOut)
async def cancel_request(
    request_id: str,
    payload: CancelRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("lab.request.create")),
    service: LabService = Depends(get_lab_service),
) -> RequestOut:
    view = await service.cancel(
        actor=_actor(request, authentication),
        request_id=request_id,
        reason=payload.reason,
    )
    return RequestOut(**view)


@router.get("/results/series", response_model=list[SeriesPointOut])
async def results_series(
    patient_id: str,
    test_code: str,
    limit: int = Query(default=50, ge=1, le=200),
    authentication: Authentication = Depends(require_permission("lab.read")),
    service: LabService = Depends(get_lab_service),
) -> list[SeriesPointOut]:
    del authentication
    rows = await service.series(
        patient_id=patient_id, test_code=test_code, limit=limit
    )
    return [SeriesPointOut(**row) for row in rows]


@imaging_router.post("/studies", response_model=ImagingStudyOut, status_code=201)
async def create_study(
    payload: ImagingStudyCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("imaging.create")),
    service: LabService = Depends(get_lab_service),
) -> ImagingStudyOut:
    row = await service.create_study(
        actor=_actor(request, authentication),
        data=payload.model_dump(exclude_none=True),
    )
    return ImagingStudyOut.model_validate(row)


@imaging_router.post(
    "/studies/{study_id}/attachments", response_model=AttachmentOut, status_code=201
)
async def add_attachment(
    study_id: str,
    payload: AttachmentCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("imaging.create")),
    service: LabService = Depends(get_lab_service),
) -> AttachmentOut:
    row = await service.add_attachment(
        actor=_actor(request, authentication),
        study_id=study_id,
        data=payload.model_dump(exclude_none=True),
    )
    return AttachmentOut.model_validate(row)


@imaging_router.get("/studies/{study_id}", response_model=StudyDetailOut)
async def study_detail(
    study_id: str,
    authentication: Authentication = Depends(require_permission("imaging.read")),
    service: LabService = Depends(get_lab_service),
) -> StudyDetailOut:
    del authentication
    return StudyDetailOut(**await service.study_detail(study_id))
