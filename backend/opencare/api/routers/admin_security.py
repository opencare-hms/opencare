# SPDX-License-Identifier: AGPL-3.0-or-later
"""Endpoint /admin/security/btg: elenco degli accessi d'emergenza."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from opencare.api.deps import get_btg_service, require_permission
from opencare.schemas.auth import BreakGlassAdminOut, to_break_glass_out
from opencare.schemas.common import Page
from opencare.services.btg import BreakGlassService

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/security/btg", response_model=Page[BreakGlassAdminOut])
async def list_break_glass(
    active: bool | None = Query(default=None),
    user_id: str | None = Query(default=None, max_length=26),
    patient_id: str | None = Query(default=None, max_length=26),
    cursor: str | None = Query(default=None, max_length=26),
    limit: int = Query(default=25, ge=1, le=100),
    _authentication=Depends(require_permission("admin.security.btg.read")),
    service: BreakGlassService = Depends(get_btg_service),
) -> Page[BreakGlassAdminOut]:
    grants = await service.list_grants(
        active=active,
        user_id=user_id,
        patient_id=patient_id,
        cursor=cursor,
        limit=limit + 1,
    )
    has_more = len(grants) > limit
    visible = grants[:limit]
    items: list[BreakGlassAdminOut] = []
    for grant in visible:
        base = to_break_glass_out(grant, active=service.is_active(grant))
        items.append(
            BreakGlassAdminOut(
                **base.model_dump(),
                username=grant.user.username if grant.user else None,
                full_name=grant.user.full_name if grant.user else None,
            )
        )
    return Page[BreakGlassAdminOut](
        items=items,
        next_cursor=visible[-1].id if has_more and visible else None,
        has_more=has_more,
    )
