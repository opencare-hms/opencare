# SPDX-License-Identifier: AGPL-3.0-or-later
"""Endpoint statistici (docs/04 §15)."""

from __future__ import annotations

from datetime import date
from typing import Any

from fastapi import APIRouter, Depends, Query, Request, Response

from opencare.api.deps import (
    client_info,
    get_stats_service,
    request_id,
    require_permission,
)
from opencare.services.auth import Authentication
from opencare.services.stats import StatsService

router = APIRouter(prefix="/stats", tags=["statistics"])


def _actor(request: Request, authentication: Authentication):
    ip, user_agent = client_info(request)
    return authentication.actor(ip=ip, user_agent=user_agent, request_id=request_id(request))


@router.get("/admissions")
async def admissions(
    start: date | None = Query(default=None),
    end: date | None = Query(default=None),
    authentication: Authentication = Depends(require_permission("stats.read")),
    service: StatsService = Depends(get_stats_service),
) -> dict[str, Any]:
    del authentication
    return await service.admissions({"start": start, "end": end})


@router.get("/er")
async def er_stats(
    start: date | None = Query(default=None),
    end: date | None = Query(default=None),
    authentication: Authentication = Depends(require_permission("stats.read")),
    service: StatsService = Depends(get_stats_service),
) -> dict[str, Any]:
    del authentication
    return await service.er({"start": start, "end": end})


@router.get("/diagnoses")
async def diagnoses(
    start: date | None = Query(default=None),
    end: date | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=200),
    authentication: Authentication = Depends(require_permission("stats.read")),
    service: StatsService = Depends(get_stats_service),
) -> dict[str, Any]:
    del authentication
    return await service.diagnoses({"start": start, "end": end, "limit": limit})


@router.get("/mortality")
async def mortality(
    start: date | None = Query(default=None),
    end: date | None = Query(default=None),
    authentication: Authentication = Depends(require_permission("stats.read")),
    service: StatsService = Depends(get_stats_service),
) -> dict[str, Any]:
    del authentication
    return await service.mortality({"start": start, "end": end})


@router.get("/performance")
async def performance(
    start: date | None = Query(default=None),
    end: date | None = Query(default=None),
    authentication: Authentication = Depends(require_permission("stats.read")),
    service: StatsService = Depends(get_stats_service),
) -> dict[str, Any]:
    del authentication
    return await service.performance({"start": start, "end": end})


@router.get("/export")
async def export_stats(
    request: Request,
    report: str = Query(default="admissions"),
    format: str = Query(default="csv"),
    start: date | None = Query(default=None),
    end: date | None = Query(default=None),
    authentication: Authentication = Depends(require_permission("stats.read")),
    service: StatsService = Depends(get_stats_service),
) -> Response:
    data, media_type, filename = await service.export(
        actor=_actor(request, authentication),
        data={"report": report, "format": format, "start": start, "end": end},
    )
    return Response(
        content=data,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
