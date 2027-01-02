# SPDX-License-Identifier: AGPL-3.0-or-later
"""Query aggregate per le statistiche (docs/04 §15)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from opencare.db.models import (
    Admission,
    Bed,
    BedAssignment,
    Department,
    Diagnosis,
    Encounter,
    ErAccess,
    ErClosure,
    Patient,
    Room,
)


class StatsRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def admissions(self, *, start: datetime, end: datetime) -> dict:
        total = int(
            await self.session.scalar(
                select(func.count(Admission.id)).where(
                    Admission.admitted_at >= start, Admission.admitted_at <= end
                )
            )
            or 0
        )
        discharged = int(
            await self.session.scalar(
                select(func.count(Admission.id)).where(
                    Admission.discharged_at.is_not(None),
                    Admission.discharged_at >= start,
                    Admission.discharged_at <= end,
                )
            )
            or 0
        )
        average_los = await self.session.scalar(
            select(func.avg(Admission.los_days)).where(
                Admission.los_days.is_not(None),
                Admission.admitted_at >= start,
                Admission.admitted_at <= end,
            )
        )
        by_department = (
            await self.session.execute(
                select(
                    Department.code,
                    Department.name,
                    func.count(func.distinct(Admission.id)).label("admissions"),
                )
                .select_from(Admission)
                .join(BedAssignment, BedAssignment.admission_id == Admission.id)
                .join(Bed, Bed.id == BedAssignment.bed_id)
                .join(Room, Room.id == Bed.room_id)
                .join(Department, Department.id == Room.department_id)
                .where(Admission.admitted_at >= start, Admission.admitted_at <= end)
                .group_by(Department.code, Department.name)
                .order_by(Department.name)
            )
        ).mappings().all()
        beds = (
            await self.session.execute(
                select(
                    Department.code,
                    Department.name,
                    func.count(Bed.id).label("beds"),
                )
                .select_from(Department)
                .outerjoin(Room, Room.department_id == Department.id)
                .outerjoin(Bed, Bed.room_id == Room.id)
                .where(Department.active.is_(True))
                .group_by(Department.code, Department.name)
                .order_by(Department.name)
            )
        ).mappings().all()
        occupancy = []
        for row in beds:
            occupied = int(
                await self.session.scalar(
                    select(func.count(BedAssignment.id))
                    .join(Bed, Bed.id == BedAssignment.bed_id)
                    .join(Room, Room.id == Bed.room_id)
                    .where(
                        Room.department_id.in_(
                            select(Department.id).where(Department.code == row["code"])
                        ),
                        BedAssignment.to_at.is_(None),
                    )
                )
                or 0
            )
            occupancy.append(
                {
                    "code": row["code"],
                    "name": row["name"],
                    "beds": int(row["beds"] or 0),
                    "occupied": occupied,
                    "rate": round(occupied / row["beds"], 4) if row["beds"] else 0.0,
                }
            )
        return {
            "admissions": total,
            "discharges": discharged,
            "average_los_days": round(float(average_los), 2) if average_los else 0.0,
            "by_department": [dict(row) for row in by_department],
            "occupancy": occupancy,
        }

    async def performance(self, *, start: datetime, end: datetime) -> dict:
        """Indicatori di performance: occupazione, rotazione letti, SDO, riammissioni."""
        admissions = await self.admissions(start=start, end=end)
        beds_total = int(
            await self.session.scalar(select(func.count(Bed.id))) or 0
        )
        occupied_now = int(
            await self.session.scalar(
                select(func.count(BedAssignment.id)).where(BedAssignment.to_at.is_(None))
            )
            or 0
        )
        discharged_rows = (
            await self.session.execute(
                select(
                    Admission.id,
                    Admission.discharge_outcome,
                    Admission.sdo_status,
                    Admission.los_days,
                    Encounter.patient_id,
                    Admission.discharged_at,
                )
                .join(Encounter, Encounter.id == Admission.encounter_id)
                .where(
                    Admission.discharged_at.is_not(None),
                    Admission.discharged_at >= start,
                    Admission.discharged_at <= end,
                )
            )
        ).mappings().all()
        discharges = len(discharged_rows)
        sdo_complete = sum(1 for row in discharged_rows if row["sdo_status"] == "COMPLETE")
        deceased = sum(1 for row in discharged_rows if row["discharge_outcome"] == "DECEASED")
        readmissions = 0
        for row in discharged_rows:
            if row["discharged_at"] is None:
                continue
            later = int(
                await self.session.scalar(
                    select(func.count(Admission.id))
                    .join(Encounter, Encounter.id == Admission.encounter_id)
                    .where(
                        Encounter.patient_id == row["patient_id"],
                        Admission.id != row["id"],
                        Admission.admitted_at > row["discharged_at"],
                    )
                )
                or 0
            )
            if later:
                readmissions += 1
        avg_los = admissions["average_los_days"]
        turnover = round(discharges / beds_total, 2) if beds_total else 0.0
        return {
            "period": {"start": start.date(), "end": end.date()},
            "beds_total": beds_total,
            "beds_occupied_now": occupied_now,
            "occupancy_rate_now": round(occupied_now / beds_total, 4) if beds_total else 0.0,
            "admissions": admissions["admissions"],
            "discharges": discharges,
            "average_los_days": avg_los,
            "bed_turnover": turnover,
            "sdo_complete": sdo_complete,
            "sdo_complete_rate": round(sdo_complete / discharges, 4) if discharges else 0.0,
            "mortality_rate": round(deceased / discharges, 4) if discharges else 0.0,
            "readmissions": readmissions,
            "readmission_rate": round(readmissions / discharges, 4) if discharges else 0.0,
        }

    async def er(self, *, start: datetime, end: datetime) -> dict:
        total = int(
            await self.session.scalar(
                select(func.count(ErAccess.id)).where(
                    ErAccess.registered_at >= start, ErAccess.registered_at <= end
                )
            )
            or 0
        )
        by_state = (
            await self.session.execute(
                select(ErAccess.state, func.count(ErAccess.id).label("count"))
                .where(
                    ErAccess.registered_at >= start, ErAccess.registered_at <= end
                )
                .group_by(ErAccess.state)
            )
        ).mappings().all()
        by_triage = (
            await self.session.execute(
                select(
                    ErAccess.current_triage_code,
                    func.count(ErAccess.id).label("count"),
                )
                .where(
                    ErAccess.registered_at >= start,
                    ErAccess.registered_at <= end,
                    ErAccess.current_triage_code.is_not(None),
                )
                .group_by(ErAccess.current_triage_code)
            )
        ).mappings().all()
        average_stay = await self.session.scalar(
            select(
                func.avg(
                    (func.julianday(ErAccess.closed_at) - func.julianday(ErAccess.registered_at))
                    * 24
                    * 60
                )
            ).where(
                ErAccess.closed_at.is_not(None),
                ErAccess.registered_at >= start,
                ErAccess.registered_at <= end,
            )
        )
        closures = (
            await self.session.execute(
                select(
                    ErClosure.outcome,
                    func.count(ErClosure.id).label("count"),
                )
                .where(ErClosure.closed_at >= start, ErClosure.closed_at <= end)
                .group_by(ErClosure.outcome)
            )
        ).mappings().all()
        return {
            "accesses": total,
            "average_stay_minutes": round(float(average_stay), 1) if average_stay else 0.0,
            "by_state": [dict(row) for row in by_state],
            "by_triage": [dict(row) for row in by_triage],
            "closures": [dict(row) for row in closures],
        }

    async def diagnoses(self, *, start: datetime, end: datetime, limit: int) -> list[dict]:
        rows = (
            await self.session.execute(
                select(
                    Diagnosis.coding_system,
                    Diagnosis.code,
                    func.count(Diagnosis.id).label("count"),
                )
                .join(Encounter, Encounter.id == Diagnosis.encounter_id)
                .where(Encounter.started_at >= start, Encounter.started_at <= end)
                .group_by(Diagnosis.coding_system, Diagnosis.code)
                .order_by(func.count(Diagnosis.id).desc())
                .limit(limit)
            )
        ).mappings().all()
        return [dict(row) for row in rows]

    async def mortality(self, *, start: datetime, end: datetime) -> dict:
        deaths = int(
            await self.session.scalar(
                select(func.count(Admission.id)).where(
                    Admission.discharge_outcome == "DECEASED",
                    Admission.discharged_at >= start,
                    Admission.discharged_at <= end,
                )
            )
            or 0
        )
        total_discharges = int(
            await self.session.scalar(
                select(func.count(Admission.id)).where(
                    Admission.discharged_at.is_not(None),
                    Admission.discharged_at >= start,
                    Admission.discharged_at <= end,
                )
            )
            or 0
        )
        rows = (
            await self.session.execute(
                select(
                    Patient.chart_number,
                    Admission.discharged_at,
                    Admission.los_days,
                )
                .select_from(Admission)
                .join(Encounter, Encounter.id == Admission.encounter_id)
                .join(Patient, Patient.id == Encounter.patient_id)
                .where(
                    Admission.discharge_outcome == "DECEASED",
                    Admission.discharged_at >= start,
                    Admission.discharged_at <= end,
                )
                .order_by(Admission.discharged_at.desc())
            )
        ).mappings().all()
        return {
            "deaths": deaths,
            "discharges": total_discharges,
            "rate": round(deaths / total_discharges, 4) if total_discharges else 0.0,
            "cases": [
                {
                    "chart_number": row["chart_number"],
                    "discharged_at": row["discharged_at"],
                    "los_days": row["los_days"],
                }
                for row in rows
            ],
        }
