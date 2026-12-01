# SPDX-License-Identifier: AGPL-3.0-or-later
"""Endpoint /admin/audit-log e /admin/audit/verify."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Query

from opencare.api.deps import get_session, require_permission
from opencare.core.timeutil import iso_z
from opencare.repositories.audit import AuditRepository
from opencare.schemas.audit import AuditEntryOut, ChainVerificationOut, to_audit_out
from opencare.schemas.common import Page
from opencare.services.audit import AuditService

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/audit-log", response_model=Page[AuditEntryOut])
async def list_audit(
    actor_id: str | None = Query(default=None, max_length=26),
    action: str | None = Query(default=None, max_length=80),
    entity: str | None = Query(default=None, max_length=64),
    entity_id: str | None = Query(default=None, max_length=64),
    patient_id: str | None = Query(default=None, max_length=26),
    occurred_from: datetime | None = Query(default=None, alias="from"),
    occurred_to: datetime | None = Query(default=None, alias="to"),
    cursor: str | None = Query(default=None, max_length=26),
    limit: int = Query(default=50, ge=1, le=200),
    _authentication=Depends(require_permission("admin.audit.read")),
    session=Depends(get_session),
) -> Page[AuditEntryOut]:
    repository = AuditRepository(session)
    rows = await repository.list_entries(
        actor_id=actor_id,
        action=action,
        entity=entity,
        entity_id=entity_id,
        patient_id=patient_id,
        occurred_from=iso_z(occurred_from) if occurred_from else None,
        occurred_to=iso_z(occurred_to) if occurred_to else None,
        cursor=cursor,
        limit=limit + 1,
    )
    has_more = len(rows) > limit
    visible = rows[:limit]
    return Page[AuditEntryOut](
        items=[to_audit_out(entry) for entry in visible],
        next_cursor=visible[-1].id if has_more and visible else None,
        has_more=has_more,
    )


@router.get("/audit-log/verify", response_model=ChainVerificationOut)
@router.get("/audit/verify", response_model=ChainVerificationOut)
async def verify_audit(
    _authentication=Depends(require_permission("admin.audit.read")),
    session=Depends(get_session),
) -> ChainVerificationOut:
    verification = await AuditService(session).verify_chain()
    return ChainVerificationOut(
        ok=verification.ok,
        checked=verification.checked,
        first_break_id=verification.first_break_id,
        reason=verification.reason,
        head_matches=verification.head_matches,
    )
