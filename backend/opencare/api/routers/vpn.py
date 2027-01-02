# SPDX-License-Identifier: AGPL-3.0-or-later
"""Endpoint del portale VPN (pubblici solo questi, in produzione)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from opencare.api.deps import (
    client_info,
    get_authentication,
    get_vpn_service,
    request_id,
)
from opencare.schemas.vpn import VpnConfigOut, VpnLoginOut, VpnLoginRequest
from opencare.services.auth import Authentication
from opencare.services.vpn import VpnService

router = APIRouter(prefix="/vpn", tags=["vpn"])


@router.post("/login", response_model=VpnLoginOut)
async def login(
    payload: VpnLoginRequest,
    request: Request,
    service: VpnService = Depends(get_vpn_service),
) -> VpnLoginOut:
    ip, user_agent = client_info(request)
    issued = await service.login(
        username=payload.username,
        password=payload.password,
        ip=ip,
        user_agent=user_agent,
        request_id=request_id(request),
    )
    return VpnLoginOut(
        access_token=issued.access_token,
        expires_in=issued.expires_in,
        username=issued.user.username,
        full_name=issued.user.full_name,
        structure=issued.user.organization.name if issued.user.organization else "",
    )


@router.get("/config", response_model=VpnConfigOut)
async def config(
    authentication: Authentication = Depends(get_authentication),
    service: VpnService = Depends(get_vpn_service),
) -> VpnConfigOut:
    return VpnConfigOut(**await service.config(authentication))
