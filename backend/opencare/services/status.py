# SPDX-License-Identifier: AGPL-3.0-or-later
"""Stato generale del paziente: una sola verità sul luogo corrente.

La proiezione ``patient_status`` è mantenuta dai moduli (ADT, PS, ambulatorio);
questo servizio la legge per tabellone, ricerca e storico e consente un override
manuale motivato che resta visibile nello storico e viene superato dal successivo
evento di modulo.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from opencare.core.config import Settings
from opencare.core.errors import AppError
from opencare.repositories.status import StatusRepository
from opencare.services.audit import AuditService


def _parse_since(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise AppError(422, "status.since_invalid") from exc
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(UTC).replace(tzinfo=None)
    return parsed


class StatusService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self.session = session
        self.settings = settings
        self.repo = StatusRepository(session)
        self.audit = AuditService(session)

    async def board(self) -> dict[str, Any]:
        rows = await self.repo.board()
        alerts = await self.repo.active_alerts([row["patient_id"] for row in rows])
        patients = [self._view(row, alerts.get(row["patient_id"], [])) for row in rows]
        by_location: dict[str, int] = {}
        by_department: dict[str, dict[str, Any]] = {}
        for item in patients:
            by_location[item["location_type"]] = by_location.get(item["location_type"], 0) + 1
            if item["department_id"]:
                bucket = by_department.setdefault(
                    item["department_id"],
                    {
                        "department_id": item["department_id"],
                        "department_name": item["department_name"],
                        "count": 0,
                    },
                )
                bucket["count"] += 1
        return {
            "patients": patients,
            "by_location": by_location,
            "by_department": sorted(
                by_department.values(), key=lambda row: row["department_name"] or ""
            ),
        }

    async def locate(self, query: str) -> dict[str, Any]:
        cleaned = (query or "").strip()
        if len(cleaned) < 2:
            raise AppError(422, "status.query_too_short", {"min_length": 2})
        rows = await self.repo.locate(cleaned)
        alerts = await self.repo.active_alerts([row["patient_id"] for row in rows])
        return {
            "query": cleaned,
            "matches": [self._view(row, alerts.get(row["patient_id"], [])) for row in rows],
        }

    async def events(self, *, since: str | None = None, limit: int = 100) -> list[dict]:
        return await self.repo.events(_parse_since(since), limit)

    async def history(self, *, patient_id: str, limit: int = 50) -> dict[str, Any]:
        patient = await self.repo.patient(patient_id)
        if patient is None:
            raise AppError(404, "patient.not_found")
        rows = await self.repo.history(patient_id, limit)
        current = await self.repo.status(patient_id)
        alerts = await self.repo.active_alerts([patient_id])
        return {
            "patient_id": patient.id,
            "chart_number": patient.chart_number,
            "current": {
                "location_type": current.location_type,
                "clinical_condition": current.clinical_condition,
                "department_id": current.department_id,
                "updated_at": current.updated_at,
            }
            if current
            else None,
            "alerts": alerts.get(patient_id, []),
            "history": [
                {
                    "id": row.id,
                    "location_type": row.location_type,
                    "department_id": row.department_id,
                    "bed_id": row.bed_id,
                    "clinical_condition": row.clinical_condition,
                    "source_event": row.source_event,
                    "from_at": row.from_at,
                    "to_at": row.to_at,
                }
                for row in rows
            ],
        }

    @staticmethod
    def _view(row: dict, alerts: list[dict]) -> dict[str, Any]:
        return {
            "patient_id": row["patient_id"],
            "chart_number": row["chart_number"],
            "last_name": row["last_name"],
            "first_name": row["first_name"],
            "sex": row["sex"],
            "birth_date": row["birth_date"],
            "identity_confirmed": bool(row["identity_confirmed"]),
            "location_type": row["location_type"],
            "clinical_condition": row["clinical_condition"],
            "encounter_id": row["encounter_id"],
            "er_access_id": row["er_access_id"],
            "department_id": row["department_id"],
            "department_code": row["department_code"],
            "department_name": row["department_name"],
            "room_code": row["room_code"],
            "bed_code": row["bed_code"],
            "since": row["updated_at"],
            "alerts": alerts,
        }


__all__ = ["StatusService"]
