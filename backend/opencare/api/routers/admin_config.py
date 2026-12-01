# SPDX-License-Identifier: AGPL-3.0-or-later
"""Endpoint amministrativi di configurazione e sistema (docs/04 §15)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Request

from opencare.api.deps import (
    client_info,
    get_admin_config_service,
    request_id,
    require_permission,
)
from opencare.core.errors import AppError
from opencare.schemas.admin_config import (
    BedCreateRequest,
    BedUpdateRequest,
    DepartmentCreateRequest,
    DepartmentUpdateRequest,
    DischargeTypeCreateRequest,
    DischargeTypeUpdateRequest,
    OrganizationUpdateRequest,
    ParameterSetRequest,
    RoleCreateRequest,
    RolePermissionsRequest,
    RoleUpdateRequest,
    RoomCreateRequest,
    RoomUpdateRequest,
)
from opencare.services.admin_config import AdminConfigService
from opencare.services.auth import Authentication

router = APIRouter(prefix="/admin", tags=["admin-config"])


def _actor(request: Request, authentication: Authentication):
    ip, user_agent = client_info(request)
    return authentication.actor(ip=ip, user_agent=user_agent, request_id=request_id(request))


@router.get("/departments")
async def departments(
    authentication: Authentication = Depends(require_permission("admin.config.read")),
    service: AdminConfigService = Depends(get_admin_config_service),
) -> list[dict[str, Any]]:
    del authentication
    return await service.departments()


@router.post("/departments", status_code=201)
async def create_department(
    payload: DepartmentCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("admin.config.write")),
    service: AdminConfigService = Depends(get_admin_config_service),
) -> dict[str, Any]:
    return await service.create_department(
        actor=_actor(request, authentication), data=payload.model_dump()
    )


@router.patch("/departments/{department_id}")
async def update_department(
    department_id: str,
    payload: DepartmentUpdateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("admin.config.write")),
    service: AdminConfigService = Depends(get_admin_config_service),
) -> dict[str, Any]:
    return await service.update_department(
        actor=_actor(request, authentication),
        department_id=department_id,
        data=payload.model_dump(exclude_none=True),
    )


@router.get("/rooms")
async def rooms(
    department_id: str | None = Query(default=None),
    authentication: Authentication = Depends(require_permission("admin.config.read")),
    service: AdminConfigService = Depends(get_admin_config_service),
) -> list[dict[str, Any]]:
    del authentication
    return await service.rooms(department_id)


@router.post("/rooms", status_code=201)
async def create_room(
    payload: RoomCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("admin.config.write")),
    service: AdminConfigService = Depends(get_admin_config_service),
) -> dict[str, Any]:
    return await service.create_room(
        actor=_actor(request, authentication), data=payload.model_dump()
    )


@router.patch("/rooms/{room_id}")
async def update_room(
    room_id: str,
    payload: RoomUpdateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("admin.config.write")),
    service: AdminConfigService = Depends(get_admin_config_service),
) -> dict[str, Any]:
    return await service.update_room(
        actor=_actor(request, authentication),
        room_id=room_id,
        data=payload.model_dump(exclude_none=True),
    )


@router.get("/beds")
async def beds(
    room_id: str | None = Query(default=None),
    authentication: Authentication = Depends(require_permission("admin.config.read")),
    service: AdminConfigService = Depends(get_admin_config_service),
) -> list[dict[str, Any]]:
    del authentication
    return await service.beds(room_id)


@router.post("/beds", status_code=201)
async def create_bed(
    payload: BedCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("admin.config.write")),
    service: AdminConfigService = Depends(get_admin_config_service),
) -> dict[str, Any]:
    return await service.create_bed(
        actor=_actor(request, authentication), data=payload.model_dump()
    )


@router.patch("/beds/{bed_id}")
async def update_bed(
    bed_id: str,
    payload: BedUpdateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("admin.config.write")),
    service: AdminConfigService = Depends(get_admin_config_service),
) -> dict[str, Any]:
    return await service.update_bed(
        actor=_actor(request, authentication),
        bed_id=bed_id,
        data=payload.model_dump(exclude_none=True),
    )


@router.get("/parameters")
async def parameters(
    authentication: Authentication = Depends(require_permission("admin.config.read")),
    service: AdminConfigService = Depends(get_admin_config_service),
) -> list[dict[str, Any]]:
    del authentication
    return await service.parameters()


@router.patch("/parameters")
async def set_parameter(
    payload: ParameterSetRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("admin.config.write")),
    service: AdminConfigService = Depends(get_admin_config_service),
) -> dict[str, Any]:
    return await service.set_parameter(
        actor=_actor(request, authentication), data=payload.model_dump()
    )


@router.get("/organization")
async def organization(
    authentication: Authentication = Depends(require_permission("admin.config.read")),
    service: AdminConfigService = Depends(get_admin_config_service),
) -> dict[str, Any]:
    del authentication
    return await service.organization()


@router.put("/organization")
async def update_organization(
    payload: OrganizationUpdateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("admin.config.write")),
    service: AdminConfigService = Depends(get_admin_config_service),
) -> dict[str, Any]:
    return await service.update_organization(
        actor=_actor(request, authentication), data=payload.model_dump(exclude_none=True)
    )


@router.get("/discharge-types")
async def discharge_types(
    authentication: Authentication = Depends(require_permission("admin.config.read")),
    service: AdminConfigService = Depends(get_admin_config_service),
) -> list[dict[str, Any]]:
    del authentication
    return await service.discharge_types()


@router.post("/discharge-types", status_code=201)
async def create_discharge_type(
    payload: DischargeTypeCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("admin.config.write")),
    service: AdminConfigService = Depends(get_admin_config_service),
) -> dict[str, Any]:
    return await service.create_discharge_type(
        actor=_actor(request, authentication), data=payload.model_dump()
    )


@router.patch("/discharge-types/{type_id}")
async def update_discharge_type(
    type_id: str,
    payload: DischargeTypeUpdateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("admin.config.write")),
    service: AdminConfigService = Depends(get_admin_config_service),
) -> dict[str, Any]:
    return await service.update_discharge_type(
        actor=_actor(request, authentication),
        type_id=type_id,
        data=payload.model_dump(exclude_none=True),
    )


@router.get("/codes")
async def search_codes(
    q: str = Query(min_length=2, max_length=40),
    limit: int = Query(default=50, ge=1, le=200),
    authentication: Authentication = Depends(require_permission("admin.config.read")),
    service: AdminConfigService = Depends(get_admin_config_service),
) -> list[dict[str, Any]]:
    del authentication
    return await service.search_codes(q=q, limit=limit)


@router.get("/roles")
async def roles(
    authentication: Authentication = Depends(require_permission("admin.roles.read")),
    service: AdminConfigService = Depends(get_admin_config_service),
) -> list[dict[str, Any]]:
    del authentication
    return await service.roles()


@router.post("/roles", status_code=201)
async def create_role(
    payload: RoleCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("admin.roles.write")),
    service: AdminConfigService = Depends(get_admin_config_service),
) -> dict[str, Any]:
    return await service.create_role(
        actor=_actor(request, authentication), data=payload.model_dump()
    )


@router.patch("/roles/{role_id}")
async def update_role(
    role_id: str,
    payload: RoleUpdateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("admin.roles.write")),
    service: AdminConfigService = Depends(get_admin_config_service),
) -> dict[str, Any]:
    return await service.update_role(
        actor=_actor(request, authentication),
        role_id=role_id,
        data=payload.model_dump(exclude_none=True),
    )


@router.put("/roles/{role_id}/permissions")
async def set_role_permissions(
    role_id: str,
    payload: RolePermissionsRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("admin.roles.write")),
    service: AdminConfigService = Depends(get_admin_config_service),
) -> dict[str, Any]:
    return await service.set_role_permissions(
        actor=_actor(request, authentication),
        role_id=role_id,
        codes=payload.permissions,
    )


@router.post("/backup", status_code=201)
async def create_backup(
    request: Request,
    authentication: Authentication = Depends(require_permission("admin.backup")),
    service: AdminConfigService = Depends(get_admin_config_service),
) -> dict[str, Any]:
    return await service.create_backup(actor=_actor(request, authentication))


@router.get("/backups")
async def backups(
    authentication: Authentication = Depends(require_permission("admin.backup")),
    service: AdminConfigService = Depends(get_admin_config_service),
) -> list[dict[str, Any]]:
    del authentication
    return await service.backups()


@router.post("/backups/{backup_id}/restore")
async def restore_backup(
    backup_id: str,
    authentication: Authentication = Depends(require_permission("admin.backup")),
    service: AdminConfigService = Depends(get_admin_config_service),
) -> dict[str, Any]:
    del authentication
    known = {row["id"] for row in await service.backups()}
    if backup_id not in known:
        raise AppError(404, "admin.backup_not_found")
    raise AppError(
        409,
        "admin.restore_requires_cli",
        {
            "command": f"python -m opencare.cli restore-backup --id {backup_id}",
            "reason": "il ripristino sostituisce il file SQLite: va eseguito a servizio fermo",
        },
    )


@router.get("/system/info")
async def system_info(
    authentication: Authentication = Depends(require_permission("admin.system.read")),
    service: AdminConfigService = Depends(get_admin_config_service),
) -> dict[str, Any]:
    del authentication
    return await service.system_info()
