# SPDX-License-Identifier: AGPL-3.0-or-later
"""Endpoint di stato generale e ricerca "dov'è ora" (docs/04 §9)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from opencare.api.deps import get_status_service, require_permission
from opencare.schemas.status import (
    BoardOut,
    LocateOut,
    StatusEventOut,
    StatusHistoryOut,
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


@router.get("/patients/{patient_id}/status/history", response_model=StatusHistoryOut)
async def status_history(
    patient_id: str,
    limit: int = Query(default=50, ge=1, le=200),
    authentication: Authentication = Depends(require_permission("patient.read")),
    service: StatusService = Depends(get_status_service),
) -> StatusHistoryOut:
    del authentication
    return StatusHistoryOut(**await service.history(patient_id=patient_id, limit=limit))

