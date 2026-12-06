# SPDX-License-Identifier: AGPL-3.0-or-later
"""Endpoint di stato generale e ricerca "dov'è ora" (docs/04 §9)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from opencare.api.deps import get_status_service, require_permission
from opencare.schemas.status import (
    BoardOut,
    LocateOut,
    StatusEventOut,
)
from opencare.services.auth import Authentication
from opencare.services.status import StatusService

router = APIRouter(tags=["status"])


@router.get("/status/board", response_model=BoardOut)
async def status_board(
    authentication: Authentication = Depends(require_permission("patient.read")),
    service: StatusService = Depends(get_status_service),
) -> BoardOut:
    del authentication
    return BoardOut(**await service.board())


@router.get("/status/locate", response_model=LocateOut)
async def status_locate(
    q: str = Query(min_length=2, max_length=120),
    authentication: Authentication = Depends(require_permission("patient.read")),
    service: StatusService = Depends(get_status_service),
) -> LocateOut:
    del authentication
    return LocateOut(**await service.locate(q))


@router.get("/status/events", response_model=list[StatusEventOut])
async def status_events(
    since: str | None = Query(default=None, max_length=40),
    limit: int = Query(default=100, ge=1, le=500),
    authentication: Authentication = Depends(require_permission("patient.read")),
    service: StatusService = Depends(get_status_service),
) -> list[StatusEventOut]:
    del authentication
    rows = await service.events(since=since, limit=limit)
    return [StatusEventOut(**row) for row in rows]

