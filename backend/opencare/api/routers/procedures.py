# SPDX-License-Identifier: AGPL-3.0-or-later
"""Endpoint delle prestazioni sanitarie: catalogo e prestazioni del ricovero."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request, Response, status

from opencare.api.deps import (
    client_info,
    get_procedure_service,
    request_id,
    require_permission,
)
from opencare.schemas.procedures import (
    AdmissionProcedureCreateRequest,
    AdmissionProcedureOut,
    CatalogPageOut,
)
from opencare.services.auth import Authentication
from opencare.services.procedures import ProcedureService

router = APIRouter(prefix="/adt", tags=["procedures"])


def _actor(request: Request, authentication: Authentication):
    ip, user_agent = client_info(request)
    return authentication.actor(ip=ip, user_agent=user_agent, request_id=request_id(request))


@router.get("/procedures/catalog", response_model=CatalogPageOut)
async def procedure_catalog(
    q: str | None = Query(default=None, max_length=120),
    category: str | None = Query(default=None, max_length=16),
    limit: int = Query(default=30, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    authentication: Authentication = Depends(require_permission("adt.read")),
    service: ProcedureService = Depends(get_procedure_service),
) -> CatalogPageOut:
    del authentication
    view = await service.catalog(query=q, category=category, limit=limit, offset=offset)
    return CatalogPageOut(**view)


@router.get(
    "/admissions/{admission_id}/procedures", response_model=list[AdmissionProcedureOut]
)
async def list_admission_procedures(
    admission_id: str,
    authentication: Authentication = Depends(require_permission("adt.read")),
    service: ProcedureService = Depends(get_procedure_service),
) -> list[AdmissionProcedureOut]:
    del authentication
    rows = await service.admission_procedures(admission_id)
    return [AdmissionProcedureOut(**row) for row in rows]


@router.post(
    "/admissions/{admission_id}/procedures",
    response_model=AdmissionProcedureOut,
    status_code=status.HTTP_201_CREATED,
)
async def add_admission_procedure(
    admission_id: str,
    payload: AdmissionProcedureCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("adt.clinical.record")),
    service: ProcedureService = Depends(get_procedure_service),
) -> AdmissionProcedureOut:
    view = await service.add_procedure(
        actor=_actor(request, authentication),
        admission_id=admission_id,
        data=payload.model_dump(exclude_none=True),
    )
    return AdmissionProcedureOut(**view)


@router.delete(
    "/admissions/{admission_id}/procedures/{record_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def remove_admission_procedure(
    admission_id: str,
    record_id: str,
    request: Request,
    authentication: Authentication = Depends(require_permission("adt.clinical.record")),
    service: ProcedureService = Depends(get_procedure_service),
) -> Response:
    await service.remove_procedure(
        actor=_actor(request, authentication),
        admission_id=admission_id,
        record_id=record_id,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


__all__ = ["router"]
