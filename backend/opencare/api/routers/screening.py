# SPDX-License-Identifier: AGPL-3.0-or-later
"""Endpoint degli screening oncologici (programmi, inviti, esclusioni, indicatori)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request

from opencare.api.deps import (
    client_info,
    get_screening_service,
    request_id,
    require_permission,
)
from opencare.schemas.screening import (
    ExclusionCreateRequest,
    ExclusionOut,
    GenerateInvitationsOut,
    GenerateInvitationsRequest,
    IndicatorsOut,
    InvitationBookRequest,
    InvitationOut,
    InvitationOutcomeRequest,
    ScreeningProgramCreateRequest,
    ScreeningProgramOut,
    SecondLevelRequest,
)
from opencare.services.auth import Authentication
from opencare.services.screening import ScreeningService

router = APIRouter(tags=["screening"])


def _actor(request: Request, authentication: Authentication):
    ip, user_agent = client_info(request)
    return authentication.actor(ip=ip, user_agent=user_agent, request_id=request_id(request))


@router.get("/screening/programs", response_model=list[ScreeningProgramOut])
async def list_programs(
    active_only: bool = Query(default=True),
    authentication: Authentication = Depends(require_permission("screening.read")),
    service: ScreeningService = Depends(get_screening_service),
) -> list[ScreeningProgramOut]:
    del authentication
    return [ScreeningProgramOut(**row) for row in await service.programs(active_only=active_only)]


@router.post("/screening/programs", response_model=ScreeningProgramOut, status_code=201)
async def create_program(
    payload: ScreeningProgramCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("screening.manage")),
    service: ScreeningService = Depends(get_screening_service),
) -> ScreeningProgramOut:
    view = await service.create_program(
        actor=_actor(request, authentication), data=payload.model_dump()
    )
    return ScreeningProgramOut(**view)


@router.get("/screening/programs/{program_id}", response_model=ScreeningProgramOut)
async def program_detail(
    program_id: str,
    authentication: Authentication = Depends(require_permission("screening.read")),
    service: ScreeningService = Depends(get_screening_service),
) -> ScreeningProgramOut:
    del authentication
    return ScreeningProgramOut(**await service.program_detail(program_id))


@router.get("/screening/programs/{program_id}/indicators", response_model=IndicatorsOut)
async def program_indicators(
    program_id: str,
    authentication: Authentication = Depends(require_permission("screening.read")),
    service: ScreeningService = Depends(get_screening_service),
) -> IndicatorsOut:
    del authentication
    return IndicatorsOut(**await service.indicators(program_id))


@router.post(
    "/screening/programs/{program_id}/invitations/generate",
    response_model=GenerateInvitationsOut,
    status_code=201,
)
async def generate_invitations(
    program_id: str,
    payload: GenerateInvitationsRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("screening.manage")),
    service: ScreeningService = Depends(get_screening_service),
) -> GenerateInvitationsOut:
    view = await service.generate_invitations(
        actor=_actor(request, authentication), program_id=program_id, data=payload.model_dump()
    )
    return GenerateInvitationsOut(**view)


@router.get("/screening/invitations", response_model=list[InvitationOut])
async def list_invitations(
    program_id: str | None = Query(default=None),
    status: str | None = Query(default=None),
    patient_id: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    authentication: Authentication = Depends(require_permission("screening.read")),
    service: ScreeningService = Depends(get_screening_service),
) -> list[InvitationOut]:
    del authentication
    rows = await service.invitations(
        program_id=program_id, status=status, patient_id=patient_id, limit=limit
    )
    return [InvitationOut(**row) for row in rows]


@router.get("/screening/invitations/{invitation_id}", response_model=InvitationOut)
async def invitation_detail(
    invitation_id: str,
    authentication: Authentication = Depends(require_permission("screening.read")),
    service: ScreeningService = Depends(get_screening_service),
) -> InvitationOut:
    del authentication
    return InvitationOut(**await service.invitation_detail(invitation_id))


@router.post("/screening/invitations/{invitation_id}/send", response_model=InvitationOut)
async def send_invitation(
    invitation_id: str,
    request: Request,
    authentication: Authentication = Depends(require_permission("screening.manage")),
    service: ScreeningService = Depends(get_screening_service),
) -> InvitationOut:
    view = await service.send_invitation(
        actor=_actor(request, authentication), invitation_id=invitation_id
    )
    return InvitationOut(**view)


@router.post("/screening/invitations/{invitation_id}/remind", response_model=InvitationOut)
async def remind_invitation(
    invitation_id: str,
    request: Request,
    authentication: Authentication = Depends(require_permission("screening.manage")),
    service: ScreeningService = Depends(get_screening_service),
) -> InvitationOut:
    view = await service.remind_invitation(
        actor=_actor(request, authentication), invitation_id=invitation_id
    )
    return InvitationOut(**view)


@router.post("/screening/invitations/{invitation_id}/book", response_model=InvitationOut)
async def book_invitation(
    invitation_id: str,
    payload: InvitationBookRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("screening.manage")),
    service: ScreeningService = Depends(get_screening_service),
) -> InvitationOut:
    view = await service.book_invitation(
        actor=_actor(request, authentication),
        invitation_id=invitation_id,
        data=payload.model_dump(),
    )
    return InvitationOut(**view)


@router.post("/screening/invitations/{invitation_id}/outcome", response_model=InvitationOut)
async def record_outcome(
    invitation_id: str,
    payload: InvitationOutcomeRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("screening.manage")),
    service: ScreeningService = Depends(get_screening_service),
) -> InvitationOut:
    view = await service.record_outcome(
        actor=_actor(request, authentication),
        invitation_id=invitation_id,
        data=payload.model_dump(exclude_none=True),
    )
    return InvitationOut(**view)


@router.post(
    "/screening/invitations/{invitation_id}/second-level", response_model=InvitationOut
)
async def record_second_level(
    invitation_id: str,
    payload: SecondLevelRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("screening.manage")),
    service: ScreeningService = Depends(get_screening_service),
) -> InvitationOut:
    view = await service.record_second_level(
        actor=_actor(request, authentication),
        invitation_id=invitation_id,
        data=payload.model_dump(exclude_none=True),
    )
    return InvitationOut(**view)


@router.get("/screening/exclusions", response_model=list[ExclusionOut])
async def list_exclusions(
    program_id: str | None = Query(default=None),
    patient_id: str | None = Query(default=None),
    active_only: bool = Query(default=False),
    limit: int = Query(default=100, ge=1, le=500),
    authentication: Authentication = Depends(require_permission("screening.read")),
    service: ScreeningService = Depends(get_screening_service),
) -> list[ExclusionOut]:
    del authentication
    rows = await service.exclusions(
        program_id=program_id,
        patient_id=patient_id,
        active_only=active_only,
        limit=limit,
    )
    return [ExclusionOut(**row) for row in rows]


@router.post("/screening/exclusions", response_model=ExclusionOut, status_code=201)
async def create_exclusion(
    payload: ExclusionCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("screening.manage")),
    service: ScreeningService = Depends(get_screening_service),
) -> ExclusionOut:
    view = await service.create_exclusion(
        actor=_actor(request, authentication), data=payload.model_dump(exclude_none=True)
    )
    return ExclusionOut(**view)
