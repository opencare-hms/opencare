# SPDX-License-Identifier: AGPL-3.0-or-later
"""Casi d'uso dell'ambulatorio.

Regole: uno slot ospita un solo appuntamento; il check-in emette un ticket di
coda; la visita apre un incontro ``OUTPATIENT`` e porta il paziente in
``IN_OUTPATIENT``; la chiusura richiede una diagnosi, chiude l'incontro, libera
la coda e riporta il paziente a ``NONE``.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import date, datetime, time, timedelta
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from opencare.core.config import Settings
from opencare.core.errors import AppError
from opencare.core.ids import new_ulid
from opencare.core.timeutil import naive_utc, utcnow
from opencare.db.models import (
    Appointment,
    AppointmentSlot,
    Clinic,
    Encounter,
    OpdVisit,
    PatientStatus,
    PatientStatusHistory,
    Prescription,
    QueueTicket,
    User,
)
from opencare.domain import enums
from opencare.domain.actor import Actor
from opencare.repositories.opd import OpdRepository
from opencare.repositories.patients import PatientRepository
from opencare.repositories.users import UserRepository
from opencare.services.audit import AuditService

_APPOINTMENT_TRANSITIONS = {
    "SCHEDULED": {"CHECKED_IN", "CANCELLED", "NO_SHOW"},
    "CHECKED_IN": {"IN_PROGRESS", "CANCELLED"},
    "IN_PROGRESS": {"COMPLETED"},
    "COMPLETED": set(),
    "CANCELLED": set(),
    "NO_SHOW": set(),
}


def _dt(value: Any, field: str) -> datetime:
    if isinstance(value, datetime):
        return naive_utc(value)
    if isinstance(value, str) and value:
        try:
            return naive_utc(datetime.fromisoformat(value.replace("Z", "+00:00")))
        except ValueError as exc:
            raise AppError(422, "opd.datetime_invalid", {"field": field}) from exc
    raise AppError(422, "opd.datetime_required", {"field": field})


def _day(value: Any, field: str = "date") -> date:
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, str) and value:
        try:
            return date.fromisoformat(value)
        except ValueError as exc:
            raise AppError(422, "opd.date_invalid", {"field": field}) from exc
    raise AppError(422, "opd.date_required", {"field": field})


def _time(value: Any, field: str) -> time:
    if isinstance(value, time):
        return value
    if isinstance(value, str) and value:
        try:
            return time.fromisoformat(value)
        except ValueError as exc:
            raise AppError(422, "opd.time_invalid", {"field": field}) from exc
    raise AppError(422, "opd.time_required", {"field": field})


class OpdService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self.session = session
        self.settings = settings
        self.repo = OpdRepository(session)
        self.patients = PatientRepository(session)
        self.audit = AuditService(session)

    # -- ambulatori -------------------------------------------------------
    async def list_clinics(self) -> list[Clinic]:
        return await self.repo.clinics()

    async def create_clinic(self, *, actor: Actor, data: Mapping[str, Any]) -> Clinic:
        code = str(data.get("code") or "").strip().upper()
        if not code:
            raise AppError(422, "opd.clinic_code_required")
        if await self.repo.clinic_by_code(code) is not None:
            raise AppError(409, "opd.clinic_exists", {"code": code})
        department_id = data.get("department_id")
        if department_id and await self.repo.department(str(department_id)) is None:
            raise AppError(404, "opd.department_not_found")
        slot_minutes = int(data.get("slot_minutes") or 20)
        if slot_minutes < 5:
            raise AppError(422, "opd.slot_minutes_invalid", {"min": 5})
        clinic = Clinic(
            id=new_ulid(),
            department_id=str(department_id) if department_id else None,
            code=code,
            name_key=str(data.get("name_key") or f"opd.clinic.{code.lower()}"),
            specialty=data.get("specialty"),
            slot_minutes=slot_minutes,
            active=bool(data.get("active", True)),
        )
        await self.repo.add_clinic(clinic)
        await self.audit.record(
            action="opd.clinic_created",
            entity="clinic",
            entity_id=clinic.id,
            actor=actor,
            reason=code,
        )
        await self.session.commit()
        return clinic

    # -- slot e agenda ----------------------------------------------------
    async def generate_slots(
        self, *, actor: Actor, data: Mapping[str, Any]
    ) -> list[AppointmentSlot]:
        clinic = await self.repo.clinic(str(data.get("clinic_id") or ""))
        if clinic is None:
            raise AppError(404, "opd.clinic_not_found")
        if not clinic.active:
            raise AppError(409, "opd.clinic_inactive")
        day = _day(data.get("date"))
        start = datetime.combine(day, _time(data.get("start_time"), "start_time"))
        end = datetime.combine(day, _time(data.get("end_time"), "end_time"))
        if end <= start:
            raise AppError(422, "opd.slot_range_invalid")
        step = timedelta(minutes=clinic.slot_minutes)
        if (end - start) > timedelta(hours=16):
            raise AppError(422, "opd.slot_range_too_long", {"max_hours": 16})
        clinician_id = str(data.get("clinician_id") or "").strip() or None
        if clinician_id is not None:
            user = await self.session.get(User, clinician_id)
            if user is None and actor.user_id:
                current = await self.session.get(User, actor.user_id)
                if current is not None:
                    user = await UserRepository(self.session).get_by_username(
                        current.organization_id, clinician_id
                    )
            if user is None:
                raise AppError(404, "admin.user_not_found", {"id": clinician_id})
            clinician_id = user.id
        slots: list[AppointmentSlot] = []
        cursor = start
        while cursor < end:
            slots.append(
                AppointmentSlot(
                    id=new_ulid(),
                    clinic_id=clinic.id,
                    clinician_id=str(clinician_id) if clinician_id else None,
                    starts_at=cursor,
                    ends_at=cursor + step,
                    status="FREE",
                )
            )
            cursor += step
        existing = {
            (slot.starts_at, slot.clinician_id)
            for slot in await self.repo.slots_between(
                clinic_id=clinic.id,
                clinician_id=str(clinician_id) if clinician_id else None,
                start=start,
                end=end,
            )
        }
        created = [slot for slot in slots if (slot.starts_at, slot.clinician_id) not in existing]
        if created:
            await self.repo.add_slots(created)
        await self.audit.record(
            action="opd.slots_generated",
            entity="appointment_slot",
            entity_id=clinic.id,
            actor=actor,
            reason=f"{day.isoformat()} creati={len(created)}",
        )
        await self.session.commit()
        return created

    async def agenda(
        self, *, day: date, clinic_id: str | None, clinician_id: str | None
    ) -> list[dict]:
        return await self.repo.agenda(
            day=day, clinic_id=clinic_id, clinician_id=clinician_id
        )

    async def update_slot(
        self, *, actor: Actor, slot_id: str, data: Mapping[str, Any]
    ) -> AppointmentSlot:
        slot = await self.repo.slot(slot_id)
        if slot is None:
            raise AppError(404, "opd.slot_not_found")
        status = str(data.get("status") or "").upper()
        if status not in ("FREE", "BLOCKED", "CANCELLED"):
            raise AppError(422, "opd.slot_status_invalid", {"status": status})
        if slot.status == "BOOKED":
            raise AppError(409, "opd.slot_booked")
        slot.status = status
        await self.session.flush()
        await self.audit.record(
            action="opd.slot_updated",
            entity="appointment_slot",
            entity_id=slot.id,
            actor=actor,
            reason=str(data.get("reason") or status)[:300],
        )
        await self.session.commit()
        return slot

    # -- appuntamenti -----------------------------------------------------
    async def book_appointment(
        self, *, actor: Actor, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        slot = await self.repo.slot(str(data.get("slot_id") or ""))
        if slot is None:
            raise AppError(404, "opd.slot_not_found")
        if slot.status != "FREE":
            raise AppError(409, "opd.slot_not_free", {"status": slot.status})
        clinic = await self.repo.clinic(slot.clinic_id)
        if clinic is None or not clinic.active:
            raise AppError(409, "opd.clinic_inactive")
        patient = await self.repo.patient(str(data.get("patient_id") or ""))
        if patient is None:
            raise AppError(404, "patient.not_found")
        if patient.status != "ACTIVE":
            raise AppError(409, "opd.patient_not_active", {"status": patient.status})
        appointment = Appointment(
            id=new_ulid(),
            slot_id=slot.id,
            patient_id=patient.id,
            clinic_id=clinic.id,
            clinician_id=slot.clinician_id,
            reason_enc=data.get("reason"),
            status="SCHEDULED",
            booker_id=actor.user_id or "",
            from_er=bool(data.get("from_er", False)),
        )
        slot.status = "BOOKED"
        await self.repo.add_appointment(appointment)
        await self.audit.record(
            action="opd.appointment_booked",
            entity="appointment",
            entity_id=appointment.id,
            patient_id=patient.id,
            actor=actor,
            reason=f"{clinic.code} {slot.starts_at.isoformat(timespec='minutes')}",
        )
        await self.session.commit()
        return await self._appointment_view(appointment)

    async def update_appointment(
        self, *, actor: Actor, appointment_id: str, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        appointment = await self.repo.appointment(appointment_id)
        if appointment is None:
            raise AppError(404, "opd.appointment_not_found")
        if appointment.status in ("COMPLETED", "CANCELLED", "NO_SHOW"):
            raise AppError(409, "opd.appointment_closed", {"status": appointment.status})
        reason = str(data.get("reason") or "").strip()
        new_slot_id = data.get("slot_id")
        if new_slot_id:
            if appointment.status != "SCHEDULED":
                raise AppError(409, "opd.appointment_not_movable", {"status": appointment.status})
            new_slot = await self.repo.slot(str(new_slot_id))
            if new_slot is None:
                raise AppError(404, "opd.slot_not_found")
            if new_slot.status != "FREE":
                raise AppError(409, "opd.slot_not_free", {"status": new_slot.status})
            old_slot = await self.repo.slot(appointment.slot_id)
            if old_slot is not None:
                old_slot.status = "FREE"
            new_slot.status = "BOOKED"
            appointment.slot_id = new_slot.id
            appointment.clinician_id = new_slot.clinician_id
            appointment.clinic_id = new_slot.clinic_id
            action = "opd.appointment_moved"
        else:
            if len(reason) < 10:
                raise AppError(422, "opd.reason_required", {"min_length": 10})
            appointment.status = "CANCELLED"
            appointment.cancellation_reason_enc = reason
            slot = await self.repo.slot(appointment.slot_id)
            if slot is not None:
                slot.status = "FREE"
            action = "opd.appointment_cancelled"
        await self.session.flush()
        await self.audit.record(
            action=action,
            entity="appointment",
            entity_id=appointment.id,
            patient_id=appointment.patient_id,
            actor=actor,
            reason=reason[:300] or f"slot={appointment.slot_id}",
        )
        await self.session.commit()
        return await self._appointment_view(appointment)

    async def check_in(self, *, actor: Actor, appointment_id: str) -> dict[str, Any]:
        appointment = await self.repo.appointment(appointment_id)
        if appointment is None:
            raise AppError(404, "opd.appointment_not_found")
        if "CHECKED_IN" not in _APPOINTMENT_TRANSITIONS[appointment.status]:
            raise AppError(
                409,
                "opd.appointment_transition_invalid",
                {"from": appointment.status, "to": "CHECKED_IN"},
            )
        now = utcnow()
        appointment.status = "CHECKED_IN"
        number = await self.repo.next_queue_number(appointment.clinic_id, now.date())
        ticket = QueueTicket(
            id=new_ulid(),
            clinic_id=appointment.clinic_id,
            patient_id=appointment.patient_id,
            appointment_id=appointment.id,
            number=number,
            status="WAITING",
            issued_at=now,
        )
        await self.repo.add_ticket(ticket)
        await self.audit.record(
            action="opd.checked_in",
            entity="appointment",
            entity_id=appointment.id,
            patient_id=appointment.patient_id,
            actor=actor,
            reason=f"ticket={number}",
        )
        await self.session.commit()
        view = await self._appointment_view(appointment)
        view["ticket"] = {
            "id": ticket.id,
            "number": ticket.number,
            "status": ticket.status,
            "issued_at": ticket.issued_at,
        }
        return view

    async def queue(
        self, *, clinic_id: str | None, day: date | None
    ) -> list[dict]:
        return await self.repo.queue(clinic_id=clinic_id, day=day)

    # -- visite -----------------------------------------------------------
    async def open_visit(self, *, actor: Actor, data: Mapping[str, Any]) -> dict[str, Any]:
        appointment_id = data.get("appointment_id")
        appointment: Appointment | None = None
        if appointment_id:
            appointment = await self.repo.appointment(str(appointment_id))
            if appointment is None:
                raise AppError(404, "opd.appointment_not_found")
            if appointment.status != "CHECKED_IN":
                raise AppError(
                    409, "opd.visit_requires_checkin", {"status": appointment.status}
                )
            if appointment.encounter_id:
                raise AppError(409, "opd.visit_exists", {"encounter_id": appointment.encounter_id})
            patient_id = appointment.patient_id
            clinic_id = appointment.clinic_id
            clinician_id = appointment.clinician_id
        else:
            patient_id = str(data.get("patient_id") or "")
            clinic_id = str(data.get("clinic_id") or "")
            clinician_id = str(data.get("clinician_id") or "").strip() or None
            if clinician_id is not None and await self.session.get(User, clinician_id) is None:
                raise AppError(404, "admin.user_not_found", {"id": clinician_id})
        patient = await self.repo.patient(patient_id)
        if patient is None:
            raise AppError(404, "patient.not_found")
        if patient.status != "ACTIVE":
            raise AppError(409, "opd.patient_not_active", {"status": patient.status})
        clinic = await self.repo.clinic(clinic_id)
        if clinic is None or not clinic.active:
            raise AppError(409, "opd.clinic_inactive")
        now = utcnow()
        encounter = Encounter(
            id=new_ulid(),
            patient_id=patient.id,
            type="OUTPATIENT",
            status="OPEN",
            department_id=clinic.department_id,
            primary_clinician_id=str(clinician_id) if clinician_id else None,
            started_at=now,
            created_by=actor.user_id or "",
        )
        await self.repo.add_encounter(encounter)
        visit = OpdVisit(
            id=new_ulid(),
            encounter_id=encounter.id,
            appointment_id=appointment.id if appointment else None,
            clinic_id=clinic.id,
            anamnesis_enc=data.get("anamnesis"),
            objective_exam_enc=data.get("objective_exam"),
            started_at=now,
            clinician_id=str(clinician_id) if clinician_id else None,
        )
        await self.repo.add_visit(visit)
        if appointment is not None:
            appointment.status = "IN_PROGRESS"
            appointment.encounter_id = encounter.id
            ticket = await self.repo.ticket_for_appointment(appointment.id)
            if ticket is not None:
                ticket.status = "IN_PROGRESS"
                ticket.called_at = ticket.called_at or now
        await self._set_patient_status(
            patient.id, "IN_OUTPATIENT", encounter.id, actor
        )
        await self.session.flush()
        await self.audit.record(
            action="opd.visit_started",
            entity="opd_visit",
            entity_id=visit.id,
            patient_id=patient.id,
            actor=actor,
            reason=clinic.code,
        )
        await self.session.commit()
        return await self._visit_view(visit)

    async def close_visit(
        self, *, actor: Actor, visit_id: str, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        visit = await self.repo.visit(visit_id)
        if visit is None:
            raise AppError(404, "opd.visit_not_found")
        if visit.ended_at is not None:
            raise AppError(409, "opd.visit_already_closed")
        diagnosis = str(data.get("diagnosis") or "").strip()
        if len(diagnosis) < 3:
            raise AppError(422, "opd.diagnosis_required", {"min_length": 3})
        now = utcnow()
        if data.get("anamnesis"):
            visit.anamnesis_enc = str(data["anamnesis"])
        if data.get("objective_exam"):
            visit.objective_exam_enc = str(data["objective_exam"])
        visit.diagnosis_enc = diagnosis
        if data.get("therapy"):
            visit.therapy_enc = str(data["therapy"])
        if data.get("follow_up"):
            visit.follow_up_enc = str(data["follow_up"])
        visit.ended_at = now
        encounter = await self.repo.encounter(visit.encounter_id)
        if encounter is not None:
            encounter.status = "CLOSED"
            encounter.ended_at = now
        if visit.appointment_id:
            appointment = await self.repo.appointment(visit.appointment_id)
            if appointment is not None:
                appointment.status = "COMPLETED"
            ticket = await self.repo.ticket_for_appointment(visit.appointment_id)
            if ticket is not None:
                ticket.status = "DONE"
        await self._set_patient_status(
            encounter.patient_id if encounter else "", "NONE", None, actor
        )
        await self.session.flush()
        await self.audit.record(
            action="opd.visit_closed",
            entity="opd_visit",
            entity_id=visit.id,
            patient_id=encounter.patient_id if encounter else None,
            actor=actor,
            reason=diagnosis[:300],
        )
        await self.session.commit()
        return await self._visit_view(visit)

    async def visit_detail(self, visit_id: str) -> dict[str, Any]:
        visit = await self.repo.visit(visit_id)
        if visit is None:
            raise AppError(404, "opd.visit_not_found")
        return await self._visit_view(visit)

    # -- prescrizioni e follow-up ----------------------------------------
    async def add_prescription(
        self, *, actor: Actor, visit_id: str, data: Mapping[str, Any]
    ) -> Prescription:
        visit = await self.repo.visit(visit_id)
        if visit is None:
            raise AppError(404, "opd.visit_not_found")
        kind = str(data.get("kind") or "").upper()
        if kind not in enums.PRESCRIPTION_KINDS:
            raise AppError(422, "opd.prescription_kind_invalid", {"kind": kind})
        payload = data.get("payload")
        if not isinstance(payload, Mapping) or not payload:
            raise AppError(422, "opd.prescription_payload_required")
        document_id = data.get("document_id")
        if document_id and await self.repo.document(str(document_id)) is None:
            raise AppError(404, "document.not_found")
        prescription = Prescription(
            id=new_ulid(),
            opd_visit_id=visit.id,
            kind=kind,
            payload_json_enc=json.dumps(dict(payload), ensure_ascii=False, sort_keys=True),
            status="ISSUED",
            issued_at=utcnow(),
            issued_by=actor.user_id or "",
            document_id=str(document_id) if document_id else None,
        )
        await self.repo.add_prescription(prescription)
        await self.audit.record(
            action="opd.prescription_issued",
            entity="prescription",
            entity_id=prescription.id,
            actor=actor,
            reason=kind,
        )
        await self.session.commit()
        return prescription

    async def prescriptions(self, visit_id: str) -> list[Prescription]:
        return await self.repo.prescriptions(visit_id)

    async def follow_ups(self, visit_id: str) -> list[Appointment]:
        return await self.repo.follow_ups(visit_id)

    async def create_follow_up(
        self, *, actor: Actor, visit_id: str, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        visit = await self.repo.visit(visit_id)
        if visit is None:
            raise AppError(404, "opd.visit_not_found")
        clinic = await self.repo.clinic(visit.clinic_id)
        if clinic is None:
            raise AppError(404, "opd.clinic_not_found")
        starts_at = _dt(data.get("starts_at"), "starts_at")
        ends_at = starts_at + timedelta(minutes=clinic.slot_minutes)
        existing = await self.repo.slots_between(
            clinic_id=clinic.id,
            clinician_id=visit.clinician_id,
            start=starts_at,
            end=ends_at,
        )
        if any(slot.starts_at == starts_at for slot in existing):
            raise AppError(409, "opd.slot_taken")
        slot = AppointmentSlot(
            id=new_ulid(),
            clinic_id=clinic.id,
            clinician_id=visit.clinician_id,
            starts_at=starts_at,
            ends_at=ends_at,
            status="BOOKED",
        )
        await self.repo.add_slots([slot])
        encounter = await self.repo.encounter(visit.encounter_id)
        appointment = Appointment(
            id=new_ulid(),
            slot_id=slot.id,
            patient_id=encounter.patient_id if encounter else "",
            clinic_id=clinic.id,
            clinician_id=visit.clinician_id,
            reason_enc=data.get("reason") or "Follow-up",
            status="SCHEDULED",
            booker_id=actor.user_id or "",
            follow_up_of_visit_id=visit.id,
        )
        await self.repo.add_appointment(appointment)
        await self.audit.record(
            action="opd.follow_up_booked",
            entity="appointment",
            entity_id=appointment.id,
            patient_id=appointment.patient_id,
            actor=actor,
            reason=starts_at.isoformat(timespec="minutes"),
        )
        await self.session.commit()
        return await self._appointment_view(appointment)

    # -- interni ----------------------------------------------------------
    async def _appointment_view(self, appointment: Appointment) -> dict[str, Any]:
        slot = await self.repo.slot(appointment.slot_id)
        clinic = await self.repo.clinic(appointment.clinic_id)
        patient = await self.repo.patient(appointment.patient_id)
        return {
            "id": appointment.id,
            "slot_id": appointment.slot_id,
            "patient_id": appointment.patient_id,
            "clinic_id": appointment.clinic_id,
            "clinic_code": clinic.code if clinic else None,
            "clinician_id": appointment.clinician_id,
            "status": appointment.status,
            "reason": appointment.reason_enc,
            "from_er": appointment.from_er,
            "encounter_id": appointment.encounter_id,
            "follow_up_of_visit_id": appointment.follow_up_of_visit_id,
            "cancellation_reason": appointment.cancellation_reason_enc,
            "starts_at": slot.starts_at if slot else None,
            "ends_at": slot.ends_at if slot else None,
            "chart_number": patient.chart_number if patient else None,
            "last_name": patient.last_name if patient else None,
            "first_name": patient.first_name if patient else None,
        }

    async def _visit_view(self, visit: OpdVisit) -> dict[str, Any]:
        encounter = await self.repo.encounter(visit.encounter_id)
        clinic = await self.repo.clinic(visit.clinic_id)
        patient = (
            await self.repo.patient(encounter.patient_id) if encounter else None
        )
        return {
            "id": visit.id,
            "encounter_id": visit.encounter_id,
            "appointment_id": visit.appointment_id,
            "clinic_id": visit.clinic_id,
            "clinic_code": clinic.code if clinic else None,
            "patient_id": encounter.patient_id if encounter else None,
            "chart_number": patient.chart_number if patient else None,
            "last_name": patient.last_name if patient else None,
            "first_name": patient.first_name if patient else None,
            "anamnesis": visit.anamnesis_enc,
            "objective_exam": visit.objective_exam_enc,
            "diagnosis": visit.diagnosis_enc,
            "therapy": visit.therapy_enc,
            "follow_up": visit.follow_up_enc,
            "started_at": visit.started_at,
            "ended_at": visit.ended_at,
            "clinician_id": visit.clinician_id,
        }

    async def _set_patient_status(
        self,
        patient_id: str,
        location: str,
        encounter_id: str | None,
        actor: Actor,
    ) -> None:
        if not patient_id:
            return
        now = utcnow()
        open_row = await self.patients.open_history_row(patient_id)
        if open_row is not None:
            await self.patients.close_history(open_row.id, now)
        status = await self.patients.get_status(patient_id)
        if status is None:
            status = PatientStatus(patient_id=patient_id)
            await self.patients.add_status(status)
        status.location_type = location
        status.encounter_id = encounter_id
        status.updated_by = actor.user_id
        if location == "NONE":
            status.department_id = None
            status.room_id = None
            status.bed_id = None
        await self.patients.add_history(
            PatientStatusHistory(
                patient_id=patient_id,
                location_type=location,
                encounter_id=encounter_id,
                clinical_condition="STABLE",
                source_event="opd.visit_started" if location != "NONE" else "opd.visit.closed",
                from_at=now,
                actor_id=actor.user_id,
                created_at=now,
            )
        )


__all__ = ["OpdService"]
