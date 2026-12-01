# SPDX-License-Identifier: AGPL-3.0-or-later
"""Endpoint /admin/structures: elenco e creazione delle strutture.

Solo gli amministratori della struttura di setup (SETUP01) possono creare
nuove strutture e il relativo primo account.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, status

from opencare.api.deps import (
    client_info,
    get_structure_service,
    request_id,
    require_permission,
)
from opencare.core.errors import AppError
from opencare.schemas.structures import (
    StructureCreatedResponse,
    StructureCreateRequest,
    StructureOut,
)
from opencare.services.auth import Authentication
from opencare.services.structures import StructureService, is_setup_structure

router = APIRouter(prefix="/admin", tags=["admin"])


async def require_setup_structure(
    authentication: Authentication = Depends(
        require_permission("admin.structures.write")
    ),
) -> Authentication:
    if not is_setup_structure(authentication.user.organization):
        raise AppError(403, "admin.structures.forbidden")
    return authentication


@router.get("/structures", response_model=list[StructureOut])
async def list_structures(
    authentication: Authentication = Depends(require_setup_structure),
    service: StructureService = Depends(get_structure_service),
) -> list[StructureOut]:
    rows = await service.list_structures()
    return [
        StructureOut(
            id=organization.id,
            code=organization.code,
            name=organization.name,
            users_count=users_count,
        )
        for organization, users_count in rows
    ]


@router.post(
    "/structures",
    response_model=StructureCreatedResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_structure(
    payload: StructureCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_setup_structure),
    service: StructureService = Depends(get_structure_service),
) -> StructureCreatedResponse:
    ip, user_agent = client_info(request)
    created = await service.create_structure(
        actor=authentication.actor(
            ip=ip, user_agent=user_agent, request_id=request_id(request)
        ),
        code=payload.code,
        name=payload.name,
        admin_username=payload.admin_username,
        admin_full_name=payload.admin_full_name,
        password=payload.password,
    )
    return StructureCreatedResponse(
        structure=StructureOut(
            id=created.structure.id,
            code=created.structure.code,
            name=created.structure.name,
            users_count=1,
        ),
        admin_username=created.admin.username,
        temporary_password=created.temporary_password,
    )
