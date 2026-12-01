# SPDX-License-Identifier: AGPL-3.0-or-later
"""Repository dell'audit log e della testa della catena di hash.

La tabella tecnica ``audit_chain_head`` (una sola riga) serializza gli
scrittori: l'``UPDATE … RETURNING`` acquisisce il lock di scrittura SQLite e
restituisce l'ultimo hash *committato*. In questo modo due transazioni
concorrenti non possono leggere lo stesso ``prev_hash`` e creare un fork,
anche se la riga di audit non è ancora visibile all'altra connessione.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from opencare.core.errors import AppError
from opencare.db.models import AuditLog


class AuditRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def acquire_prev_hash(self) -> str:
        result = await self.session.execute(
            text(
                "UPDATE audit_chain_head SET last_seq = last_seq + 1 "
                "WHERE id = 1 RETURNING last_hash"
            )
        )
        value = result.scalar_one_or_none()
        if value is None:
            raise AppError(500, "audit.chain_head_missing")
        return str(value)

    async def set_head_hash(self, hash_value: str) -> None:
        await self.session.execute(
            text("UPDATE audit_chain_head SET last_hash = :value WHERE id = 1"),
            {"value": hash_value},
        )

    async def add(self, entry: AuditLog) -> AuditLog:
        self.session.add(entry)
        await self.session.flush()
        return entry

    async def head_hash(self) -> str | None:
        value = await self.session.scalar(
            text("SELECT last_hash FROM audit_chain_head WHERE id = 1")
        )
        return str(value) if value is not None else None

    async def last_hash(self) -> str | None:
        value = await self.session.scalar(
            text("SELECT hash FROM audit_log ORDER BY rowid DESC LIMIT 1")
        )
        return str(value) if value is not None else None

    async def count(self) -> int:
        value = await self.session.scalar(text("SELECT COUNT(*) FROM audit_log"))
        return int(value or 0)

    async def stream_chain(self) -> AsyncIterator[dict[str, Any]]:
        result = await self.session.stream(text("SELECT * FROM audit_log ORDER BY rowid ASC"))
        async for row in result.mappings():
            yield dict(row)

    async def rowid_for(self, entry_id: str) -> int | None:
        value = await self.session.scalar(
            text("SELECT rowid FROM audit_log WHERE id = :entry_id"), {"entry_id": entry_id}
        )
        return int(value) if value is not None else None

    async def list_entries(
        self,
        *,
        actor_id: str | None = None,
        action: str | None = None,
        entity: str | None = None,
        entity_id: str | None = None,
        patient_id: str | None = None,
        occurred_from: str | None = None,
        occurred_to: str | None = None,
        cursor: str | None = None,
        limit: int = 50,
    ) -> list[AuditLog]:
        stmt = select(AuditLog).order_by(text("audit_log.rowid DESC")).limit(limit)
        if actor_id:
            stmt = stmt.where(AuditLog.actor_id == actor_id)
        if action:
            stmt = stmt.where(AuditLog.action == action)
        if entity:
            stmt = stmt.where(AuditLog.entity == entity)
        if entity_id:
            stmt = stmt.where(AuditLog.entity_id == entity_id)
        if patient_id:
            stmt = stmt.where(AuditLog.patient_id == patient_id)
        if occurred_from:
            stmt = stmt.where(AuditLog.occurred_at >= occurred_from)
        if occurred_to:
            stmt = stmt.where(AuditLog.occurred_at <= occurred_to)
        if cursor:
            rowid = await self.rowid_for(cursor)
            if rowid is None:
                raise AppError(400, "pagination.invalid_cursor")
            stmt = stmt.where(text("audit_log.rowid < :cursor_rowid")).params(
                cursor_rowid=rowid
            )
        return list((await self.session.scalars(stmt)).all())
