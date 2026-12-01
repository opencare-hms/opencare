# SPDX-License-Identifier: AGPL-3.0-or-later
"""Scrittura e verifica dell'audit log con catena di hash."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from opencare.core.audit import (
    AUDIT_FIELDS,
    GENESIS_HASH,
    canonical_event,
    chain_hash,
    compute_hash,
)
from opencare.core.ids import new_ulid
from opencare.core.timeutil import iso_z
from opencare.db.models import AuditLog
from opencare.domain.actor import Actor
from opencare.repositories.audit import AuditRepository


def _clip(value: str | None, size: int) -> str | None:
    if value is None:
        return None
    return value[:size]


@dataclass(frozen=True)
class ChainVerification:
    ok: bool
    checked: int
    first_break_id: str | None = None
    reason: str | None = None
    head_matches: bool | None = None


class AuditService:
    def __init__(self, session) -> None:  # noqa: ANN001 - AsyncSession
        self.session = session
        self.repo = AuditRepository(session)

    async def record(
        self,
        *,
        action: str,
        entity: str,
        actor: Actor | None = None,
        entity_id: str | None = None,
        patient_id: str | None = None,
        reason: str | None = None,
        break_glass_grant_id: str | None = None,
        before_hash: str | None = None,
        after_hash: str | None = None,
    ) -> AuditLog:
        prev_hash = await self.repo.acquire_prev_hash()
        values: dict[str, Any] = {
            "id": new_ulid(),
            "occurred_at": iso_z(datetime.now(UTC)),
            "actor_id": actor.user_id if actor else None,
            "actor_role": _clip(actor.role if actor else None, 64),
            "action": _clip(action, 80),
            "entity": _clip(entity, 64),
            "entity_id": _clip(entity_id, 64),
            "patient_id": _clip(patient_id, 26),
            "request_id": _clip(actor.request_id if actor else None, 40),
            "ip": _clip(actor.ip if actor else None, 64),
            "user_agent": _clip(actor.user_agent if actor else None, 255),
            "reason": reason,
            "break_glass_grant_id": _clip(break_glass_grant_id, 26),
            "before_hash": before_hash,
            "after_hash": after_hash,
        }
        digest = chain_hash(prev_hash, values)
        entry = AuditLog(**values, prev_hash=prev_hash, hash=digest)
        await self.repo.add(entry)
        await self.repo.set_head_hash(digest)
        return entry

    async def verify_chain(self) -> ChainVerification:
        prev = GENESIS_HASH
        checked = 0
        async for row in self.repo.stream_chain():
            checked += 1
            values = {field: row.get(field) for field in AUDIT_FIELDS}
            if row["prev_hash"] != prev:
                return ChainVerification(
                    ok=False,
                    checked=checked,
                    first_break_id=row["id"],
                    reason="prev_hash_mismatch",
                )
            if row["hash"] != compute_hash(prev, canonical_event(values)):
                return ChainVerification(
                    ok=False,
                    checked=checked,
                    first_break_id=row["id"],
                    reason="hash_mismatch",
                )
            prev = row["hash"]

        head = await self.repo.head_hash()
        head_matches = None if head is None else head == prev
        if head_matches is False:
            return ChainVerification(
                ok=False, checked=checked, reason="head_mismatch", head_matches=False
            )
        return ChainVerification(ok=True, checked=checked, head_matches=head_matches)
