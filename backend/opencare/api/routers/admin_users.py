# SPDX-License-Identifier: AGPL-3.0-or-later
"""Endpoint /admin/users, /admin/roles, /admin/permissions."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request, status

from opencare.api.deps import (
    client_info,
    get_user_service,
    request_id,
    require_permission,
)
from opencare.core.errors import AppError
from opencare.repositories.users import RoleRepository
from opencare.schemas.common import Page
from opencare.schemas.users import (
    PasswordResetResponse,
    PermissionOut,
    RoleOut,
    RolesUpdateRequest,
    UserAdminOut,
    UserCreatedResponse,
    UserCreateRequest,
    UserUpdateRequest,
    to_user_admin_out,
)
from opencare.services.auth import Authentication
from opencare.services.users import UserAdminService

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/users", response_model=Page[UserAdminOut])
async def list_users(
    q: str | None = Query(default=None, max_length=120),
    cursor: str | None = Query(default=None, max_length=26),
    limit: int = Query(default=25, ge=1, le=100),
    authentication: Authentication = Depends(require_permission("admin.users.write")),
    service: UserAdminService = Depends(get_user_service),
) -> Page[UserAdminOut]:
    rows = await service.list_users(
        organization_id=authentication.user.organization_id,
        q=q,
        cursor=cursor,
        limit=limit + 1,
    )
    has_more = len(rows) > limit
    visible = rows[:limit]
    return Page[UserAdminOut](
        items=[to_user_admin_out(user) for user in visible],
        next_cursor=visible[-1].id if has_more and visible else None,
        has_more=has_more,
    )


@router.post(
    "/users", response_model=UserCreatedResponse, status_code=status.HTTP_201_CREATED
)
async def create_user(
    payload: UserCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("admin.users.write")),
    service: UserAdminService = Depends(get_user_service),
) -> UserCreatedResponse:
    ip, user_agent = client_info(request)
    created = await service.create_user(
        actor=authentication.actor(
            ip=ip, user_agent=user_agent, request_id=request_id(request)
        ),
        username=payload.username,
        full_name=payload.full_name,
        professional_role=payload.professional_role,
        password=payload.password,
        email=payload.email,
        phone=payload.phone,
        license_number=payload.license_number,
        role_codes=payload.role_codes,
        department_ids=payload.department_ids,
        organization_id=authentication.user.organization_id,
    )
    return UserCreatedResponse(
        user=to_user_admin_out(created.user),
        temporary_password=created.temporary_password,
    )


@router.get("/users/{user_id}", response_model=UserAdminOut)
async def get_user(
    user_id: str,
    authentication: Authentication = Depends(require_permission("admin.users.write")),
    service: UserAdminService = Depends(get_user_service),
) -> UserAdminOut:
    user = await service.get_or_404(
        user_id, organization_id=authentication.user.organization_id
    )
    return to_user_admin_out(user)


@router.patch("/users/{user_id}", response_model=UserAdminOut)
async def update_user(
    user_id: str,
    payload: UserUpdateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("admin.users.write")),
    service: UserAdminService = Depends(get_user_service),
) -> UserAdminOut:
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        raise AppError(400, "admin.nothing_to_update")
    ip, user_agent = client_info(request)
    user = await service.update_user(
        actor=authentication.actor(
            ip=ip, user_agent=user_agent, request_id=request_id(request)
        ),
        user_id=user_id,
        changes=changes,
        organization_id=authentication.user.organization_id,
    )
    return to_user_admin_out(user)


@router.put("/users/{user_id}/roles", response_model=UserAdminOut)
async def set_roles(
    user_id: str,
    payload: RolesUpdateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("admin.users.write")),
    service: UserAdminService = Depends(get_user_service),
) -> UserAdminOut:
    ip, user_agent = client_info(request)
    user = await service.set_roles(
        actor=authentication.actor(
            ip=ip, user_agent=user_agent, request_id=request_id(request)
        ),
        user_id=user_id,
        role_codes=payload.role_codes,
        organization_id=authentication.user.organization_id,
    )
    return to_user_admin_out(user)


@router.post("/users/{user_id}/reset-password", response_model=PasswordResetResponse)
async def reset_password(
    user_id: str,
    request: Request,
    authentication: Authentication = Depends(require_permission("admin.users.write")),
    service: UserAdminService = Depends(get_user_service),
) -> PasswordResetResponse:
    ip, user_agent = client_info(request)
    temp_password = await service.reset_password(
        actor=authentication.actor(
            ip=ip, user_agent=user_agent, request_id=request_id(request)
        ),
        user_id=user_id,
        organization_id=authentication.user.organization_id,
    )
    return PasswordResetResponse(user_id=user_id, temporary_password=temp_password)


@router.get("/roles", response_model=list[RoleOut])
async def list_roles(
    authentication: Authentication = Depends(require_permission("admin.roles.read")),
    service: UserAdminService = Depends(get_user_service),
) -> list[RoleOut]:
    roles = await RoleRepository(service.session).list_all()
    return [
        RoleOut(
            code=role.code,
            name_key=role.name_key,
            description_key=role.description_key,
            is_system=role.is_system,
            permissions=sorted(permission.code for permission in role.permissions),
        )
        for role in roles
    ]


@router.get("/permissions", response_model=list[PermissionOut])
async def list_permissions(
    authentication: Authentication = Depends(require_permission("admin.roles.read")),
    service: UserAdminService = Depends(get_user_service),
) -> list[PermissionOut]:
    permissions = await RoleRepository(service.session).list_permissions()
    return [
        PermissionOut(
            code=permission.code,
            module=permission.module,
            description_key=permission.description_key,
        )
        for permission in permissions
    ]
