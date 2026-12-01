# SPDX-License-Identifier: AGPL-3.0-or-later
"""Endpoint /auth: login, refresh, logout, sessione, password, break-the-glass."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response, status
from fastapi.responses import JSONResponse

from opencare.api.deps import (
    client_info,
    get_app_settings,
    get_auth_service,
    get_authentication,
    get_btg_service,
    request_id,
    require_permission,
)
from opencare.api.errors import error_body
from opencare.core.config import Settings
from opencare.core.errors import AppError
from opencare.schemas.auth import (
    BreakGlassOut,
    BreakGlassRequest,
    LoginRequest,
    PasswordChangeRequest,
    SessionOut,
    TokenResponse,
    UserOut,
    to_break_glass_out,
    to_user_out,
)
from opencare.services.auth import Authentication, AuthService, IssuedSession
from opencare.services.btg import BreakGlassService

router = APIRouter(prefix="/auth", tags=["auth"])


def _set_auth_cookies(response: Response, settings: Settings, issued: IssuedSession) -> None:
    max_age = settings.refresh_token_ttl_days * 86_400
    response.set_cookie(
        settings.refresh_cookie_name,
        issued.refresh_token,
        max_age=max_age,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="strict",
        path=settings.refresh_cookie_path,
    )
    response.set_cookie(
        settings.csrf_cookie_name,
        issued.csrf_token,
        max_age=max_age,
        httponly=False,
        secure=settings.cookie_secure,
        samesite="strict",
        path="/",
    )


def _clear_auth_cookies(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        settings.refresh_cookie_name,
        path=settings.refresh_cookie_path,
        secure=settings.cookie_secure,
        httponly=True,
        samesite="strict",
    )
    response.delete_cookie(
        settings.csrf_cookie_name,
        path="/",
        secure=settings.cookie_secure,
        samesite="strict",
    )


def _token_response(issued: IssuedSession) -> TokenResponse:
    return TokenResponse(
        access_token=issued.access_token,
        expires_in=issued.expires_in,
        csrf_token=issued.csrf_token,
        user=to_user_out(
            issued.user, roles=issued.roles, permissions=issued.permissions
        ),
    )


@router.post("/login", response_model=TokenResponse)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    settings: Settings = Depends(get_app_settings),
    service: AuthService = Depends(get_auth_service),
) -> TokenResponse:
    ip, user_agent = client_info(request)
    issued = await service.login(
        structure_code=payload.structure_code,
        username=payload.username,
        password=payload.password,
        ip=ip,
        user_agent=user_agent,
        request_id=request_id(request),
    )
    _set_auth_cookies(response, settings, issued)
    return _token_response(issued)


@router.post("/refresh", response_model=TokenResponse)
async def refresh(
    request: Request,
    response: Response,
    settings: Settings = Depends(get_app_settings),
    service: AuthService = Depends(get_auth_service),
) -> Response:
    ip, user_agent = client_info(request)
    try:
        issued = await service.refresh(
            refresh_token=request.cookies.get(settings.refresh_cookie_name),
            csrf_header=request.headers.get("X-CSRF-Token"),
            csrf_cookie=request.cookies.get(settings.csrf_cookie_name),
            ip=ip,
            user_agent=user_agent,
            request_id=request_id(request),
        )
    except AppError as exc:
        failed = JSONResponse(
            status_code=exc.status_code,
            content=error_body(
                exc.code, params=exc.params, request_id=request_id(request)
            ),
        )
        _clear_auth_cookies(failed, settings)
        return failed

    _set_auth_cookies(response, settings, issued)
    return _token_response(issued)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    request: Request,
    response: Response,
    authentication: Authentication = Depends(get_authentication),
    settings: Settings = Depends(get_app_settings),
    service: AuthService = Depends(get_auth_service),
) -> None:
    ip, user_agent = client_info(request)
    await service.logout(
        authentication=authentication,
        ip=ip,
        user_agent=user_agent,
        request_id=request_id(request),
    )
    _clear_auth_cookies(response, settings)
    response.status_code = status.HTTP_204_NO_CONTENT


@router.get("/me", response_model=UserOut)
async def me(
    authentication: Authentication = Depends(get_authentication),
) -> UserOut:
    return to_user_out(
        authentication.user,
        roles=list(authentication.roles),
        permissions=list(authentication.permissions),
    )


@router.get("/sessions", response_model=list[SessionOut])
async def list_sessions(
    authentication: Authentication = Depends(get_authentication),
    service: AuthService = Depends(get_auth_service),
) -> list[SessionOut]:
    rows = await service.list_sessions(authentication.user.id)
    return [
        SessionOut(
            id=row.id,
            issued_at=row.issued_at,
            expires_at=row.expires_at,
            ip=row.ip,
            user_agent=row.user_agent,
            current=row.id == authentication.session.id,
        )
        for row in rows
    ]


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_session(
    session_id: str,
    request: Request,
    response: Response,
    authentication: Authentication = Depends(get_authentication),
    service: AuthService = Depends(get_auth_service),
) -> None:
    ip, user_agent = client_info(request)
    await service.revoke_session(
        authentication=authentication,
        session_id=session_id,
        ip=ip,
        user_agent=user_agent,
        request_id=request_id(request),
    )
    response.status_code = status.HTTP_204_NO_CONTENT


@router.post("/password/change", status_code=status.HTTP_204_NO_CONTENT)
async def change_password(
    payload: PasswordChangeRequest,
    request: Request,
    response: Response,
    authentication: Authentication = Depends(get_authentication),
    service: AuthService = Depends(get_auth_service),
) -> None:
    ip, user_agent = client_info(request)
    await service.change_password(
        authentication=authentication,
        current_password=payload.current_password,
        new_password=payload.new_password,
        ip=ip,
        user_agent=user_agent,
        request_id=request_id(request),
    )
    response.status_code = status.HTTP_204_NO_CONTENT


@router.post(
    "/break-glass",
    response_model=BreakGlassOut,
    status_code=status.HTTP_201_CREATED,
)
async def request_break_glass(
    payload: BreakGlassRequest,
    request: Request,
    authentication: Authentication = Depends(
        require_permission("security.btg.request")
    ),
    service: BreakGlassService = Depends(get_btg_service),
) -> BreakGlassOut:
    ip, user_agent = client_info(request)
    grant = await service.request(
        actor=authentication.actor(
            ip=ip, user_agent=user_agent, request_id=request_id(request)
        ),
        patient_id=payload.patient_id,
        reason=payload.reason,
        scope=payload.scope,
        duration_minutes=payload.duration_minutes,
    )
    return to_break_glass_out(grant, active=service.is_active(grant))


@router.delete("/break-glass/{grant_id}", response_model=BreakGlassOut)
async def revoke_break_glass(
    grant_id: str,
    request: Request,
    authentication: Authentication = Depends(
        require_permission("security.btg.request")
    ),
    service: BreakGlassService = Depends(get_btg_service),
) -> BreakGlassOut:
    ip, user_agent = client_info(request)
    grant = await service.revoke(
        actor=authentication.actor(
            ip=ip, user_agent=user_agent, request_id=request_id(request)
        ),
        grant_id=grant_id,
        allow_others=authentication.has("admin.security.btg.read"),
    )
    return to_break_glass_out(grant, active=service.is_active(grant))
