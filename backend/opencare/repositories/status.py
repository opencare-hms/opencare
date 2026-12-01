# SPDX-License-Identifier: AGPL-3.0-or-later
"""Repository dello stato generale del paziente (nessun commit)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from opencare.db.models import (
    Department,
    Patient,
    PatientAlert,
    PatientStatus,
    PatientStatusHistory,
)

_BOARD_SQL = """
SELECT ps.id AS status_id, ps.patient_id, ps.location_type, ps.clinical_condition,
       ps.encounter_id, ps.er_access_id, ps.department_id, ps.room_id, ps.bed_id,
       ps.updated_at,
       p.chart_number, p.last_name, p.first_name, p.sex, p.birth_date,
       p.identity_confirmed, p.status AS patient_status,
       d.code AS department_code, d.name AS department_name, d.kind AS department_kind,
       r.code AS room_code, b.code AS bed_code
FROM patient_status ps
JOIN patients p ON p.id = ps.patient_id
LEFT JOIN departments d ON d.id = ps.department_id
LEFT JOIN rooms r ON r.id = ps.room_id
LEFT JOIN beds b ON b.id = ps.bed_id
WHERE ps.location_type <> 'NONE'
  AND p.status = 'ACTIVE'
"""


class StatusRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def board(self) -> list[dict]:
        result = await self.session.execute(
            text(_BOARD_SQL + " ORDER BY d.name, r.code, b.code, p.last_name")
        )
        return [dict(row) for row in result.mappings()]

    async def locate(self, query: str) -> list[dict]:
        result = await self.session.execute(
            text(
                _BOARD_SQL
                + """
                  AND (p.chart_number = :exact
                       OR p.last_name LIKE :like
                       OR p.first_name LIKE :like)
                ORDER BY p.last_name, p.first_name
                LIMIT 20
                """
            ),
            {"exact": query.strip(), "like": f"%{query.strip()}%"},
        )
        return [dict(row) for row in result.mappings()]

    async def active_alerts(self, patient_ids: list[str]) -> dict[str, list[dict]]:
        if not patient_ids:
            return {}
        rows = (
            await self.session.scalars(
                select(PatientAlert)
                .where(
                    PatientAlert.patient_id.in_(patient_ids),
                    PatientAlert.active_to.is_(None),
                )
                .order_by(PatientAlert.severity.desc())
            )
        ).all()
        grouped: dict[str, list[dict]] = {}
        for alert in rows:
            grouped.setdefault(alert.patient_id, []).append(
                {
                    "kind": alert.kind,
                    "severity": alert.severity,
                    "description": alert.description,
                    "active_from": alert.active_from,
                }
            )
        return grouped

    async def events(self, since: datetime | None, limit: int) -> list[dict]:
        stmt = (
            select(PatientStatusHistory, Patient)
            .join(Patient, Patient.id == PatientStatusHistory.patient_id)
            .order_by(PatientStatusHistory.from_at)
            .limit(limit)
        )
        if since is not None:
            stmt = stmt.where(PatientStatusHistory.from_at > since)
        rows = (await self.session.execute(stmt)).all()
        return [
            {
                "id": history.id,
                "patient_id": history.patient_id,
                "chart_number": patient.chart_number,
                "location_type": history.location_type,
                "department_id": history.department_id,
                "bed_id": history.bed_id,
                "clinical_condition": history.clinical_condition,
                "source_event": history.source_event,
                "from_at": history.from_at,
                "to_at": history.to_at,
            }
            for history, patient in rows
        ]

    async def history(self, patient_id: str, limit: int) -> list[PatientStatusHistory]:
        return list(
            (
                await self.session.scalars(
                    select(PatientStatusHistory)
                    .where(PatientStatusHistory.patient_id == patient_id)
                    .order_by(PatientStatusHistory.from_at.desc())
                    .limit(limit)
                )
            ).all()
        )

    async def patient(self, patient_id: str) -> Patient | None:
        return await self.session.get(Patient, patient_id)

    async def department(self, department_id: str) -> Department | None:
        return await self.session.get(Department, department_id)

    async def status(self, patient_id: str) -> PatientStatus | None:
        return await self.session.scalar(
            select(PatientStatus).where(PatientStatus.patient_id == patient_id)
        )



__all__ = ["StatusRepository"]
