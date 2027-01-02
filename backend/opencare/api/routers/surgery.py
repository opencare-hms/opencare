# SPDX-License-Identifier: AGPL-3.0-or-later
"""Endpoint del blocco operatorio (sedute, lista operatoria, check-list, registro)."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query, Request

from opencare.api.deps import client_info, get_surgery_service, request_id, require_permission
from opencare.schemas.surgery import (
    CancelRequest,
    ChecklistRequest,
    ProcedureCreateRequest,
    ProcedureOut,
    ProcedureRecordRequest,
    SessionCreateRequest,
    SessionOut,
)
from opencare.services.auth import Authentication
from opencare.services.surgery import SurgeryService

router = APIRouter(tags=["surgery"])


def _actor(request: Request, authentication: Authentication):
    ip, user_agent = client_info(request)
    return authentication.actor(ip=ip, user_agent=user_agent, request_id=request_id(request))


@router.get("/surgery/sessions", response_model=list[SessionOut])
async def list_sessions(
    on_date: date | None = Query(default=None),
    status: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    authentication: Authentication = Depends(require_permission("surgery.read")),
    service: SurgeryService = Depends(get_surgery_service),
) -> list[SessionOut]:
    del authentication
    rows = await service.sessions(on_date=on_date, status=status, limit=limit)
    return [SessionOut(**row) for row in rows]


@router.post("/surgery/sessions", response_model=SessionOut, status_code=201)
async def create_session(
    payload: SessionCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("surgery.plan")),
    service: SurgeryService = Depends(get_surgery_service),
) -> SessionOut:
    view = await service.create_session(
        actor=_actor(request, authentication), data=payload.model_dump(exclude_none=True)
    )
    return SessionOut(**view)


@router.get("/surgery/sessions/{session_id}", response_model=SessionOut)
async def session_detail(
    session_id: str,
    authentication: Authentication = Depends(require_permission("surgery.read")),
    service: SurgeryService = Depends(get_surgery_service),
) -> SessionOut:
    del authentication
    return SessionOut(**await service.session_detail(session_id))


@router.post("/surgery/sessions/{session_id}/close", response_model=SessionOut)
async def close_session(
    session_id: str,
    request: Request,
    authentication: Authentication = Depends(require_permission("surgery.record")),
    service: SurgeryService = Depends(get_surgery_service),
) -> SessionOut:
    view = await service.close_session(
        actor=_actor(request, authentication), session_id=session_id
    )
    return SessionOut(**view)


@router.post("/surgery/sessions/{session_id}/cancel", response_model=SessionOut)
async def cancel_session(
    session_id: str,
    request: Request,
    authentication: Authentication = Depends(require_permission("surgery.plan")),
    service: SurgeryService = Depends(get_surgery_service),
) -> SessionOut:
    view = await service.cancel_session(
        actor=_actor(request, authentication), session_id=session_id
    )
    return SessionOut(**view)


@router.post(
    "/surgery/sessions/{session_id}/procedures", response_model=ProcedureOut, status_code=201
)
async def schedule_procedure(
    session_id: str,
    payload: ProcedureCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("surgery.plan")),
    service: SurgeryService = Depends(get_surgery_service),
) -> ProcedureOut:
    view = await service.schedule_procedure(
        actor=_actor(request, authentication),
        session_id=session_id,
        data=payload.model_dump(exclude_none=True),
    )
    return ProcedureOut(**view)


@router.get("/surgery/procedures/{procedure_id}", response_model=ProcedureOut)
async def procedure_detail(
    procedure_id: str,
    authentication: Authentication = Depends(require_permission("surgery.read")),
    service: SurgeryService = Depends(get_surgery_service),
) -> ProcedureOut:
    del authentication
    return ProcedureOut(**await service.procedure_detail(procedure_id))


@router.post("/surgery/procedures/{procedure_id}/start", response_model=ProcedureOut)
async def start_procedure(
    procedure_id: str,
    request: Request,
    authentication: Authentication = Depends(require_permission("surgery.record")),
    service: SurgeryService = Depends(get_surgery_service),
) -> ProcedureOut:
    view = await service.start_procedure(
        actor=_actor(request, authentication), procedure_id=procedure_id
    )
    return ProcedureOut(**view)


@router.post("/surgery/procedures/{procedure_id}/complete", response_model=ProcedureOut)
async def complete_procedure(
    procedure_id: str,
    payload: ProcedureRecordRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("surgery.record")),
    service: SurgeryService = Depends(get_surgery_service),
) -> ProcedureOut:
    view = await service.complete_procedure(
        actor=_actor(request, authentication),
        procedure_id=procedure_id,
        data=payload.model_dump(exclude_none=True),
    )
    return ProcedureOut(**view)


@router.post("/surgery/procedures/{procedure_id}/cancel", response_model=ProcedureOut)
async def cancel_procedure(
    procedure_id: str,
    payload: CancelRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("surgery.plan")),
    service: SurgeryService = Depends(get_surgery_service),
) -> ProcedureOut:
    view = await service.cancel_procedure(
        actor=_actor(request, authentication),
        procedure_id=procedure_id,
        data=payload.model_dump(),
    )
    return ProcedureOut(**view)


@router.post("/surgery/procedures/{procedure_id}/checklist", response_model=ProcedureOut)
async def complete_checklist(
    procedure_id: str,
    payload: ChecklistRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("surgery.record")),
    service: SurgeryService = Depends(get_surgery_service),
) -> ProcedureOut:
    view = await service.checklist(
        actor=_actor(request, authentication),
        procedure_id=procedure_id,
        data=payload.model_dump(),
    )
    return ProcedureOut(**view)


@router.put("/surgery/procedures/{procedure_id}/record", response_model=ProcedureOut)
async def record_procedure(
    procedure_id: str,
    payload: ProcedureRecordRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("surgery.record")),
    service: SurgeryService = Depends(get_surgery_service),
) -> ProcedureOut:
    view = await service.record(
        actor=_actor(request, authentication),
        procedure_id=procedure_id,
        data=payload.model_dump(exclude_none=True),
    )
    return ProcedureOut(**view)
