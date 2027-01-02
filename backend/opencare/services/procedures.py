# SPDX-License-Identifier: AGPL-3.0-or-later
"""Casi d'uso delle prestazioni sanitarie: catalogo e prestazioni del ricovero."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from opencare.core.config import Settings
from opencare.core.errors import AppError
from opencare.core.ids import new_ulid
from opencare.core.timeutil import utcnow
from opencare.db.models import AdmissionProcedure, HealthcareProcedure, User
from opencare.domain import enums
from opencare.domain.actor import Actor
from opencare.repositories.procedures import ProcedureRepository
from opencare.services.audit import AuditService


class ProcedureService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self.session = session
        self.settings = settings
        self.repo = ProcedureRepository(session)
        self.audit = AuditService(session)

    # -- catalogo -----------------------------------------------------------
    async def catalog(
        self,
        *,
        query: str | None,
        category: str | None,
        limit: int,
        offset: int,
    ) -> dict[str, Any]:
        normalized_category = category.upper() if category else None
        if normalized_category and normalized_category not in enums.PROCEDURE_CATEGORIES:
            raise AppError(422, "procedure.category_invalid", {"category": category})
        trimmed = (query or "").strip() or None
        rows, total = await self.repo.catalog(
            query=trimmed,
            category=normalized_category,
            limit=min(max(limit, 1), 100),
            offset=max(offset, 0),
        )
        return {
            "items": [self._catalog_out(row) for row in rows],
            "total": total,
            "offset": max(offset, 0),
            "limit": min(max(limit, 1), 100),
        }

    # -- prestazioni del ricovero ------------------------------------------
    async def admission_procedures(self, admission_id: str) -> list[dict[str, Any]]:
        await self._context(admission_id)
        rows = await self.repo.rows_for_admission(admission_id)
        result = []
        for row, procedure in rows:
            author = await self.session.get(User, row.recorded_by)
            result.append(self._row_out(row, procedure, author.full_name if author else None))
        return result

    async def add_procedure(
        self, *, actor: Actor, admission_id: str, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        admission, encounter = await self._context(admission_id)
        procedure = await self.repo.procedure(str(data.get("procedure_id") or ""))
        if procedure is None or not procedure.active:
            raise AppError(404, "procedure.not_found", {"id": data.get("procedure_id")})
        performed_on = data.get("performed_on")
        if isinstance(performed_on, str) and performed_on:
            performed_on = date.fromisoformat(performed_on)
        if not isinstance(performed_on, date):
            performed_on = utcnow().date()
        notes = str(data.get("notes") or "").strip() or None
        row = AdmissionProcedure(
            id=new_ulid(),
            admission_id=admission.id,
            procedure_id=procedure.id,
            performed_on=performed_on,
            quantity=int(data.get("quantity") or 1),
            recorded_by=actor.user_id or "",
        )
        row.notes_enc = notes
        await self.repo.add(row)
        await self.session.flush()
        await self.audit.record(
            action="adt.procedure_added",
            entity="admission",
            entity_id=admission.id,
            patient_id=encounter.patient_id,
            actor=actor,
            reason=f"{procedure.code} x{row.quantity}",
        )
        await self.session.commit()
        author = await self.session.get(User, row.recorded_by)
        return self._row_out(row, procedure, author.full_name if author else None)

    async def remove_procedure(
        self, *, actor: Actor, admission_id: str, record_id: str
    ) -> None:
        admission, encounter = await self._context(admission_id)
        row = await self.repo.row(record_id)
        if row is None or row.admission_id != admission.id:
            raise AppError(404, "procedure.record_not_found", {"id": record_id})
        procedure = await self.repo.procedure(row.procedure_id)
        await self.repo.delete(row)
        await self.audit.record(
            action="adt.procedure_removed",
            entity="admission",
            entity_id=admission.id,
            patient_id=encounter.patient_id,
            actor=actor,
            reason=procedure.code if procedure else record_id,
        )
        await self.session.commit()

    # -- helper -------------------------------------------------------------
    async def _context(self, admission_id: str):
        context = await self.repo.admission_context(admission_id)
        if context is None:
            raise AppError(404, "adt.admission_not_found", {"id": admission_id})
        return context

    def _catalog_out(self, row: HealthcareProcedure) -> dict[str, Any]:
        return {
            "id": row.id,
            "code": row.code,
            "name": row.name,
            "category": row.category,
            "tariff": row.tariff,
            "active": row.active,
        }

    def _row_out(
        self,
        row: AdmissionProcedure,
        procedure: HealthcareProcedure,
        author_name: str | None,
    ) -> dict[str, Any]:
        return {
            "id": row.id,
            "admission_id": row.admission_id,
            "procedure_id": row.procedure_id,
            "code": procedure.code,
            "name": procedure.name,
            "category": procedure.category,
            "tariff": procedure.tariff,
            "quantity": row.quantity,
            "performed_on": row.performed_on,
            "notes": row.notes_enc,
            "recorded_by": row.recorded_by,
            "recorded_by_name": author_name,
            "created_at": row.created_at,
        }


__all__ = ["ProcedureService"]
