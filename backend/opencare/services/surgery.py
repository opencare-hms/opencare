# SPDX-License-Identifier: AGPL-3.0-or-later
"""Casi d'uso del blocco operatorio."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from opencare.core.config import Settings
from opencare.core.errors import AppError
from opencare.core.ids import new_ulid
from opencare.core.timeutil import naive_utc, utcnow
from opencare.db.models import OperatingSession, SurgicalProcedure
from opencare.domain import enums
from opencare.domain.actor import Actor
from opencare.repositories.surgery import SurgeryRepository
from opencare.services.audit import AuditService

_CHECKLIST_ORDER = ("SIGN_IN", "TIME_OUT", "SIGN_OUT")
_CHECKLIST_FIELD = {
    "SIGN_IN": "sign_in_at",
    "TIME_OUT": "time_out_at",
    "SIGN_OUT": "sign_out_at",
}


def _as_date(value: Any) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value))


def _as_datetime(value: Any) -> datetime | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return naive_utc(value)
    return naive_utc(datetime.fromisoformat(str(value).replace("Z", "+00:00")))


class SurgeryService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self.session = session
        self.settings = settings
        self.repo = SurgeryRepository(session)
        self.audit = AuditService(session)

    # -- sedute -------------------------------------------------------------
    async def sessions(
        self, *, on_date: date | None, status: str | None, limit: int
    ) -> list[dict[str, Any]]:
        rows = await self.repo.sessions(on_date=on_date, status=status, limit=limit)
        result = []
        for session, room_name in rows:
            procedures = await self.repo.procedures(session.id)
            view = self._session_out(session, room_name)
            view["procedure_count"] = len(procedures)
            view["planned_count"] = sum(1 for row in procedures if row.status == "PLANNED")
            view["completed_count"] = sum(1 for row in procedures if row.status == "COMPLETED")
            result.append(view)
        return result

    async def create_session(self, *, actor: Actor, data: Mapping[str, Any]) -> dict[str, Any]:
        session_date = _as_date(data.get("session_date")) or utcnow().date()
        room_id = data.get("room_id") or None
        room_name = None
        if room_id:
            room = await self.repo.room(str(room_id))
            if room is None:
                raise AppError(404, "surgery.room_not_found")
            room_name = room.name
        start_at = _as_datetime(data.get("start_at"))
        end_at = _as_datetime(data.get("end_at"))
        if start_at and end_at and end_at <= start_at:
            raise AppError(422, "surgery.time_range_invalid")
        operating = OperatingSession(
            id=new_ulid(),
            room_id=str(room_id) if room_id else None,
            session_date=session_date,
            start_at=start_at,
            end_at=end_at,
            status="PLANNED",
            notes_enc=data.get("notes"),
            created_by=actor.user_id or "",
        )
        await self.repo.add_session(operating)
        await self.session.flush()
        await self.audit.record(
            action="surgery.session_created",
            entity="operating_session",
            entity_id=operating.id,
            actor=actor,
            reason=f"data={session_date.isoformat()}",
        )
        await self.session.commit()
        return self._session_out(operating, room_name)

    async def session_detail(self, session_id: str) -> dict[str, Any]:
        operating = await self._session(session_id)
        room = await self.repo.room(operating.room_id) if operating.room_id else None
        view = self._session_out(operating, room.name if room else None)
        view["procedures"] = [
            await self._procedure_out(procedure)
            for procedure in await self.repo.procedures(operating.id)
        ]
        return view

    async def close_session(self, *, actor: Actor, session_id: str) -> dict[str, Any]:
        operating = await self._session(session_id)
        if operating.status not in ("PLANNED", "IN_PROGRESS"):
            raise AppError(409, "surgery.session_not_open", {"status": operating.status})
        open_rows = [
            row
            for row in await self.repo.procedures(operating.id)
            if row.status in ("PLANNED", "IN_PROGRESS")
        ]
        if open_rows:
            raise AppError(409, "surgery.session_has_open_procedures", {"count": len(open_rows)})
        operating.status = "CLOSED"
        operating.end_at = operating.end_at or utcnow()
        await self.session.flush()
        await self.audit.record(
            action="surgery.session_closed",
            entity="operating_session",
            entity_id=operating.id,
            actor=actor,
        )
        await self.session.commit()
        return await self.session_detail(operating.id)

    async def cancel_session(self, *, actor: Actor, session_id: str) -> dict[str, Any]:
        operating = await self._session(session_id)
        if operating.status != "PLANNED":
            raise AppError(409, "surgery.session_not_open", {"status": operating.status})
        for row in await self.repo.procedures(operating.id):
            if row.status == "PLANNED":
                row.status = "CANCELLED"
        operating.status = "CANCELLED"
        await self.session.flush()
        await self.audit.record(
            action="surgery.session_cancelled",
            entity="operating_session",
            entity_id=operating.id,
            actor=actor,
        )
        await self.session.commit()
        return await self.session_detail(operating.id)

    # -- lista operatoria ---------------------------------------------------
    async def schedule_procedure(
        self, *, actor: Actor, session_id: str, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        operating = await self._session(session_id)
        if operating.status not in ("PLANNED", "IN_PROGRESS"):
            raise AppError(409, "surgery.session_not_open", {"status": operating.status})
        patient = await self.repo.patient(str(data.get("patient_id") or ""))
        if patient is None:
            raise AppError(404, "patient.not_found")
        if patient.status != "ACTIVE":
            raise AppError(409, "surgery.patient_not_active", {"status": patient.status})
        admission_id = data.get("admission_id") or None
        if admission_id and await self.repo.admission(str(admission_id)) is None:
            raise AppError(404, "adt.admission_not_found")
        name = str(data.get("procedure_name") or "").strip()
        if not name:
            raise AppError(422, "surgery.procedure_name_required")
        urgency = str(data.get("urgency") or "ELECTIVE").upper()
        if urgency not in enums.SURGERY_URGENCIES:
            raise AppError(422, "surgery.urgency_invalid", {"urgency": urgency})
        anesthesia_type = str(data.get("anesthesia_type") or "NONE").upper()
        if anesthesia_type not in enums.SURGERY_ANESTHESIA_TYPES:
            raise AppError(422, "surgery.anesthesia_type_invalid")
        asa = data.get("asa_class")
        if asa is not None and not (1 <= int(asa) <= 5):
            raise AppError(422, "surgery.asa_invalid")
        procedure = SurgicalProcedure(
            id=new_ulid(),
            session_id=operating.id,
            patient_id=patient.id,
            admission_id=str(admission_id) if admission_id else None,
            procedure_code=data.get("procedure_code") or None,
            procedure_name_enc=name,
            urgency=urgency,
            status="PLANNED",
            scheduled_at=_as_datetime(data.get("scheduled_at")),
            surgeon_id=data.get("surgeon_id") or None,
            anesthetist_id=data.get("anesthetist_id") or None,
            anesthesia_type=anesthesia_type,
            asa_class=int(asa) if asa is not None else None,
            created_by=actor.user_id or "",
        )
        await self.repo.add_procedure(procedure)
        await self.session.flush()
        await self.audit.record(
            action="surgery.procedure_scheduled",
            entity="surgical_procedure",
            entity_id=procedure.id,
            patient_id=patient.id,
            actor=actor,
            reason=f"{urgency} {anesthesia_type}",
        )
        await self.session.commit()
        return await self._procedure_out(procedure)

    async def procedure_detail(self, procedure_id: str) -> dict[str, Any]:
        return await self._procedure_out(await self._procedure(procedure_id))

    async def start_procedure(self, *, actor: Actor, procedure_id: str) -> dict[str, Any]:
        procedure = await self._procedure(procedure_id)
        if procedure.status != "PLANNED":
            raise AppError(409, "surgery.procedure_not_planned", {"status": procedure.status})
        operating = await self._session(procedure.session_id)
        if operating.status in ("CLOSED", "CANCELLED"):
            raise AppError(409, "surgery.session_not_open", {"status": operating.status})
        procedure.status = "IN_PROGRESS"
        procedure.started_at = utcnow()
        operating.status = "IN_PROGRESS"
        if operating.start_at is None:
            operating.start_at = procedure.started_at
        await self.session.flush()
        await self.audit.record(
            action="surgery.procedure_started",
            entity="surgical_procedure",
            entity_id=procedure.id,
            patient_id=procedure.patient_id,
            actor=actor,
        )
        await self.session.commit()
        return await self._procedure_out(procedure)

    async def complete_procedure(
        self, *, actor: Actor, procedure_id: str, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        procedure = await self._procedure(procedure_id)
        if procedure.status != "IN_PROGRESS":
            raise AppError(409, "surgery.procedure_not_in_progress", {"status": procedure.status})
        await self._apply_record(procedure, data)
        self._require_checklist(procedure, "TIME_OUT")
        self._require_checklist(procedure, "SIGN_OUT")
        procedure.status = "COMPLETED"
        procedure.ended_at = utcnow()
        await self.session.flush()
        await self.audit.record(
            action="surgery.procedure_completed",
            entity="surgical_procedure",
            entity_id=procedure.id,
            patient_id=procedure.patient_id,
            actor=actor,
        )
        await self.session.commit()
        return await self._procedure_out(procedure)

    async def cancel_procedure(
        self, *, actor: Actor, procedure_id: str, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        procedure = await self._procedure(procedure_id)
        if procedure.status not in ("PLANNED", "IN_PROGRESS"):
            raise AppError(409, "surgery.procedure_closed", {"status": procedure.status})
        reason = str(data.get("reason") or "").strip()
        if len(reason) < 4:
            raise AppError(422, "surgery.cancel_reason_too_short", {"min_length": 4})
        procedure.status = "CANCELLED"
        procedure.cancel_reason_enc = reason
        procedure.ended_at = utcnow()
        await self.session.flush()
        await self.audit.record(
            action="surgery.procedure_cancelled",
            entity="surgical_procedure",
            entity_id=procedure.id,
            patient_id=procedure.patient_id,
            actor=actor,
            reason=reason,
        )
        await self.session.commit()
        return await self._procedure_out(procedure)

    async def checklist(
        self, *, actor: Actor, procedure_id: str, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        procedure = await self._procedure(procedure_id)
        if procedure.status not in ("PLANNED", "IN_PROGRESS"):
            raise AppError(409, "surgery.procedure_closed", {"status": procedure.status})
        phase = str(data.get("phase") or "").upper()
        if phase not in _CHECKLIST_ORDER:
            raise AppError(422, "surgery.checklist_phase_invalid", {"phase": phase})
        field = _CHECKLIST_FIELD[phase]
        if getattr(procedure, field) is not None:
            raise AppError(409, "surgery.checklist_already_done", {"phase": phase})
        index = _CHECKLIST_ORDER.index(phase)
        if index > 0:
            previous = _CHECKLIST_ORDER[index - 1]
            if getattr(procedure, _CHECKLIST_FIELD[previous]) is None:
                raise AppError(409, "surgery.checklist_order", {"previous": previous})
        if phase == "SIGN_IN" and procedure.status != "PLANNED":
            raise AppError(409, "surgery.checklist_phase_state", {"phase": phase})
        if phase in ("TIME_OUT", "SIGN_OUT") and procedure.status != "IN_PROGRESS":
            raise AppError(409, "surgery.checklist_phase_state", {"phase": phase})
        if data.get("confirmed") is False:
            raise AppError(422, "surgery.checklist_not_confirmed")
        setattr(procedure, field, utcnow())
        await self.session.flush()
        await self.audit.record(
            action="surgery.checklist_completed",
            entity="surgical_procedure",
            entity_id=procedure.id,
            patient_id=procedure.patient_id,
            actor=actor,
            reason=phase,
        )
        await self.session.commit()
        return await self._procedure_out(procedure)

    async def record(
        self, *, actor: Actor, procedure_id: str, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        procedure = await self._procedure(procedure_id)
        if procedure.status == "CANCELLED":
            raise AppError(409, "surgery.procedure_closed", {"status": procedure.status})
        await self._apply_record(procedure, data)
        await self.session.flush()
        await self.audit.record(
            action="surgery.procedure_recorded",
            entity="surgical_procedure",
            entity_id=procedure.id,
            patient_id=procedure.patient_id,
            actor=actor,
        )
        await self.session.commit()
        return await self._procedure_out(procedure)

    # -- helper -------------------------------------------------------------
    async def _apply_record(
        self, procedure: SurgicalProcedure, data: Mapping[str, Any]
    ) -> None:
        if "anesthesia_type" in data and data["anesthesia_type"] is not None:
            anesthesia_type = str(data["anesthesia_type"]).upper()
            if anesthesia_type not in enums.SURGERY_ANESTHESIA_TYPES:
                raise AppError(422, "surgery.anesthesia_type_invalid")
            procedure.anesthesia_type = anesthesia_type
        if "asa_class" in data and data["asa_class"] is not None:
            asa = int(data["asa_class"])
            if not (1 <= asa <= 5):
                raise AppError(422, "surgery.asa_invalid")
            procedure.asa_class = asa
        if "anesthesia_notes" in data and data["anesthesia_notes"] is not None:
            procedure.anesthesia_enc = data["anesthesia_notes"]
        if "report" in data and data["report"] is not None:
            procedure.report_enc = data["report"]
        if "specimens_count" in data and data["specimens_count"] is not None:
            count = int(data["specimens_count"])
            if count < 0:
                raise AppError(422, "surgery.specimens_invalid")
            procedure.specimens_count = count
        if "blood_loss_ml" in data and data["blood_loss_ml"] is not None:
            loss = int(data["blood_loss_ml"])
            if loss < 0:
                raise AppError(422, "surgery.blood_loss_invalid")
            procedure.blood_loss_ml = loss
        for key, column in (
            ("premedication", "premedication_enc"),
            ("induction", "induction_enc"),
            ("maintenance", "maintenance_enc"),
            ("emergence", "emergence_enc"),
            ("airway", "airway_enc"),
            ("monitoring", "monitoring_enc"),
            ("findings", "findings_enc"),
            ("closure", "closure_enc"),
            ("team", "team_enc"),
        ):
            if key in data and data[key] is not None:
                setattr(procedure, column, data[key])

    def _require_checklist(self, procedure: SurgicalProcedure, phase: str) -> None:
        if getattr(procedure, _CHECKLIST_FIELD[phase]) is None:
            raise AppError(409, "surgery.checklist_required", {"phase": phase})

    async def _session(self, session_id: str) -> OperatingSession:
        operating = await self.repo.get_session(session_id)
        if operating is None:
            raise AppError(404, "surgery.session_not_found")
        return operating

    async def _procedure(self, procedure_id: str) -> SurgicalProcedure:
        procedure = await self.repo.procedure(procedure_id)
        if procedure is None:
            raise AppError(404, "surgery.procedure_not_found")
        return procedure

    def _session_out(self, operating: OperatingSession, room_name: str | None) -> dict[str, Any]:
        return {
            "id": operating.id,
            "room_id": operating.room_id,
            "room_name": room_name,
            "session_date": operating.session_date,
            "start_at": operating.start_at,
            "end_at": operating.end_at,
            "status": operating.status,
            "notes": operating.notes_enc,
            "created_at": operating.created_at,
        }

    async def _procedure_out(self, procedure: SurgicalProcedure) -> dict[str, Any]:
        patient = await self.repo.patient(procedure.patient_id)
        return {
            "id": procedure.id,
            "session_id": procedure.session_id,
            "patient_id": procedure.patient_id,
            "chart_number": patient.chart_number if patient else None,
            "last_name": patient.last_name if patient else None,
            "first_name": patient.first_name if patient else None,
            "birth_date": patient.birth_date if patient else None,
            "admission_id": procedure.admission_id,
            "procedure_code": procedure.procedure_code,
            "procedure_name": procedure.procedure_name_enc,
            "urgency": procedure.urgency,
            "status": procedure.status,
            "scheduled_at": procedure.scheduled_at,
            "started_at": procedure.started_at,
            "ended_at": procedure.ended_at,
            "surgeon_id": procedure.surgeon_id,
            "anesthetist_id": procedure.anesthetist_id,
            "anesthesia_type": procedure.anesthesia_type,
            "asa_class": procedure.asa_class,
            "sign_in_at": procedure.sign_in_at,
            "time_out_at": procedure.time_out_at,
            "sign_out_at": procedure.sign_out_at,
            "anesthesia_notes": procedure.anesthesia_enc,
            "report": procedure.report_enc,
            "specimens_count": procedure.specimens_count,
            "blood_loss_ml": procedure.blood_loss_ml,
            "premedication": procedure.premedication_enc,
            "induction": procedure.induction_enc,
            "maintenance": procedure.maintenance_enc,
            "emergence": procedure.emergence_enc,
            "airway": procedure.airway_enc,
            "monitoring": procedure.monitoring_enc,
            "findings": procedure.findings_enc,
            "closure": procedure.closure_enc,
            "team": procedure.team_enc,
            "cancel_reason": procedure.cancel_reason_enc,
            "created_at": procedure.created_at,
        }


__all__ = ["SurgeryService"]
