# SPDX-License-Identifier: AGPL-3.0-or-later
"""Schemi dell'audit log e della verifica della catena."""

from __future__ import annotations

from pydantic import BaseModel

from opencare.db.models import AuditLog


class AuditEntryOut(BaseModel):
    id: str
    occurred_at: str
    actor_id: str | None = None
    actor_role: str | None = None
    action: str
    entity: str
    entity_id: str | None = None
    patient_id: str | None = None
    request_id: str | None = None
    ip: str | None = None
    user_agent: str | None = None
    reason: str | None = None
    break_glass_grant_id: str | None = None
    prev_hash: str
    hash: str


class ChainVerificationOut(BaseModel):
    ok: bool
    checked: int
    first_break_id: str | None = None
    reason: str | None = None
    head_matches: bool | None = None


def to_audit_out(entry: AuditLog) -> AuditEntryOut:
    return AuditEntryOut(
        id=entry.id,
        occurred_at=entry.occurred_at,
        actor_id=entry.actor_id,
        actor_role=entry.actor_role,
        action=entry.action,
        entity=entry.entity,
        entity_id=entry.entity_id,
        patient_id=entry.patient_id,
        request_id=entry.request_id,
        ip=entry.ip,
        user_agent=entry.user_agent,
        reason=entry.reason,
        break_glass_grant_id=entry.break_glass_grant_id,
        prev_hash=entry.prev_hash,
        hash=entry.hash,
    )
