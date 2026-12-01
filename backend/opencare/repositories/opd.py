# SPDX-License-Identifier: AGPL-3.0-or-later
"""Repository dell'ambulatorio (nessun commit)."""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from opencare.db.models import (
    Appointment,
    AppointmentSlot,
    Clinic,
    ClinicalDocument,
    Department,
    Encounter,
    OpdVisit,
    Patient,
    Prescription,
    QueueTicket,
)


class OpdRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # -- ambulatori -------------------------------------------------------
    async def clinics(self) -> list[Clinic]:
        return list(
            (await self.session.scalars(select(Clinic).order_by(Clinic.code))).all()
        )

    async def clinic(self, clinic_id: str) -> Clinic | None:
        return await self.session.get(Clinic, clinic_id)

    async def clinic_by_code(self, code: str) -> Clinic | None:
        return await self.session.scalar(select(Clinic).where(Clinic.code == code))

    async def add_clinic(self, clinic: Clinic) -> Clinic:
        self.session.add(clinic)
        await self.session.flush()
        return clinic

    async def department(self, department_id: str) -> Department | None:
        return await self.session.get(Department, department_id)

    # -- slot -------------------------------------------------------------
    async def slot(self, slot_id: str) -> AppointmentSlot | None:
        return await self.session.get(AppointmentSlot, slot_id)

    async def add_slots(self, slots: list[AppointmentSlot]) -> list[AppointmentSlot]:
        self.session.add_all(slots)
        await self.session.flush()
        return slots

    async def slots_between(
        self,
        *,
        clinic_id: str,
        clinician_id: str | None,
        start: datetime,
        end: datetime,
    ) -> list[AppointmentSlot]:
        stmt = select(AppointmentSlot).where(
            AppointmentSlot.clinic_id == clinic_id,
            AppointmentSlot.starts_at >= start,
            AppointmentSlot.starts_at < end,
        )
        if clinician_id:
            stmt = stmt.where(AppointmentSlot.clinician_id == clinician_id)
        return list((await self.session.scalars(stmt)).all())

    async def agenda(
        self,
        *,
        day: date,
        clinic_id: str | None,
        clinician_id: str | None,
    ) -> list[dict]:
        clauses = ["date(s.starts_at) = :day"]
        params: dict[str, object] = {"day": day.isoformat()}
        if clinic_id:
            clauses.append("s.clinic_id = :clinic_id")
            params["clinic_id"] = clinic_id
        if clinician_id:
            clauses.append("s.clinician_id = :clinician_id")
            params["clinician_id"] = clinician_id
        result = await self.session.execute(
            text(
                "SELECT s.id AS slot_id, s.clinic_id, s.clinician_id, s.starts_at, "
                "s.ends_at, s.status AS slot_status, c.code AS clinic_code, "
                "c.name_key AS clinic_name_key, "
                "a.id AS appointment_id, a.status AS appointment_status, "
                "a.patient_id, a.reason_enc, p.chart_number, p.last_name, p.first_name "
                "FROM appointment_slots s "
                "JOIN clinics c ON c.id = s.clinic_id "
                "LEFT JOIN appointments a ON a.slot_id = s.id "
                "LEFT JOIN patients p ON p.id = a.patient_id "
                f"WHERE {' AND '.join(clauses)} "
                "ORDER BY s.starts_at"
            ),
            params,
        )
        return [dict(row) for row in result.mappings()]

    # -- appuntamenti -----------------------------------------------------
    async def appointment(self, appointment_id: str) -> Appointment | None:
        return await self.session.get(Appointment, appointment_id)

    async def appointment_by_slot(self, slot_id: str) -> Appointment | None:
        return await self.session.scalar(
            select(Appointment).where(Appointment.slot_id == slot_id)
        )

    async def add_appointment(self, appointment: Appointment) -> Appointment:
        self.session.add(appointment)
        await self.session.flush()
        return appointment

    async def appointments_for_patient(
        self, patient_id: str, limit: int = 20
    ) -> list[Appointment]:
        return list(
            (
                await self.session.scalars(
                    select(Appointment)
                    .where(Appointment.patient_id == patient_id)
                    .order_by(Appointment.created_at.desc())
                    .limit(limit)
                )
            ).all()
        )

    # -- coda -------------------------------------------------------------
    async def next_queue_number(self, clinic_id: str, day: date) -> int:
        value = await self.session.scalar(
            select(func.max(QueueTicket.number)).where(
                QueueTicket.clinic_id == clinic_id,
                func.date(QueueTicket.issued_at) == day.isoformat(),
            )
        )
        return int(value or 0) + 1

    async def add_ticket(self, ticket: QueueTicket) -> QueueTicket:
        self.session.add(ticket)
        await self.session.flush()
        return ticket

    async def ticket_for_appointment(self, appointment_id: str) -> QueueTicket | None:
        return await self.session.scalar(
            select(QueueTicket)
            .where(QueueTicket.appointment_id == appointment_id)
            .order_by(QueueTicket.issued_at.desc())
        )

    async def queue(self, *, clinic_id: str | None, day: date | None) -> list[dict]:
        clauses = ["t.status IN ('WAITING', 'CALLED', 'IN_PROGRESS')"]
        params: dict[str, object] = {}
        if clinic_id:
            clauses.append("t.clinic_id = :clinic_id")
            params["clinic_id"] = clinic_id
        if day is not None:
            clauses.append("date(t.issued_at) = :day")
            params["day"] = day.isoformat()
        result = await self.session.execute(
            text(
                "SELECT t.id, t.clinic_id, t.patient_id, t.appointment_id, t.number, "
                "t.status, t.issued_at, t.called_at, c.code AS clinic_code, "
                "p.chart_number, p.last_name, p.first_name, "
                "a.status AS appointment_status "
                "FROM queue_tickets t "
                "JOIN clinics c ON c.id = t.clinic_id "
                "JOIN patients p ON p.id = t.patient_id "
                "LEFT JOIN appointments a ON a.id = t.appointment_id "
                f"WHERE {' AND '.join(clauses)} "
                "ORDER BY t.number"
            ),
            params,
        )
        return [dict(row) for row in result.mappings()]

    # -- visite -----------------------------------------------------------
    async def visit(self, visit_id: str) -> OpdVisit | None:
        return await self.session.get(OpdVisit, visit_id)

    async def add_visit(self, visit: OpdVisit) -> OpdVisit:
        self.session.add(visit)
        await self.session.flush()
        return visit

    async def encounter(self, encounter_id: str) -> Encounter | None:
        return await self.session.get(Encounter, encounter_id)

    async def add_encounter(self, encounter: Encounter) -> Encounter:
        self.session.add(encounter)
        await self.session.flush()
        return encounter

    async def patient(self, patient_id: str) -> Patient | None:
        return await self.session.get(Patient, patient_id)

    async def document(self, document_id: str) -> ClinicalDocument | None:
        return await self.session.get(ClinicalDocument, document_id)

    # -- prescrizioni -----------------------------------------------------
    async def add_prescription(self, prescription: Prescription) -> Prescription:
        self.session.add(prescription)
        await self.session.flush()
        return prescription

    async def prescriptions(self, visit_id: str) -> list[Prescription]:
        return list(
            (
                await self.session.scalars(
                    select(Prescription)
                    .where(Prescription.opd_visit_id == visit_id)
                    .order_by(Prescription.issued_at)
                )
            ).all()
        )

    async def follow_ups(self, visit_id: str) -> list[Appointment]:
        return list(
            (
                await self.session.scalars(
                    select(Appointment)
                    .where(Appointment.follow_up_of_visit_id == visit_id)
                    .order_by(Appointment.created_at)
                )
            ).all()
        )


__all__ = ["OpdRepository"]
