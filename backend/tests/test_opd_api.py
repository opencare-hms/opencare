# SPDX-License-Identifier: AGPL-3.0-or-later
"""Ambulatorio: agenda, prenotazioni, coda e visita."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any
from uuid import uuid4

import httpx
from sqlalchemy import select

from opencare.db.models import Department
from tests.support import API


async def create_patient(client: httpx.AsyncClient) -> dict[str, Any]:
    response = await client.post(
        f"{API}/patients",
        json={
            "last_name": f"Ambul {uuid4().hex[:6]}",
            "first_name": "Giulia",
            "birth_date": "1985-09-23",
            "sex": "F",
            "birth_place": "Siracusa",
            "fiscal_code": None,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def department_id(app) -> str:
    async with app.state.db.session() as session:
        value = await session.scalar(
            select(Department.id).order_by(Department.code)
        )
        assert value is not None
        return value


async def test_full_outpatient_flow(
    admin_client: httpx.AsyncClient, app, user_factory
) -> None:
    dept = await department_id(app)
    clinic = await admin_client.post(
        f"{API}/opd/clinics",
        json={
            "code": "CARDIO",
            "name_key": "opd.clinic.cardiology",
            "department_id": dept,
            "slot_minutes": 20,
        },
    )
    assert clinic.status_code == 201, clinic.text
    clinic_id = clinic.json()["id"]
    clinics = await admin_client.get(f"{API}/opd/clinics")
    assert [row["code"] for row in clinics.json()] == ["CARDIO"]

    day = date.today()
    slots = await admin_client.post(
        f"{API}/opd/slots",
        json={
            "clinic_id": clinic_id,
            "date": day.isoformat(),
            "start_time": "09:00",
            "end_time": "10:00",
        },
    )
    assert slots.status_code == 201, slots.text
    assert len(slots.json()) == 3
    slot_id = slots.json()[0]["id"]

    agenda = await admin_client.get(
        f"{API}/opd/agenda", params={"date": day.isoformat(), "clinic_id": clinic_id}
    )
    assert agenda.status_code == 200
    assert len(agenda.json()) == 3
    assert agenda.json()[0]["slot_status"] == "FREE"

    patient = await create_patient(admin_client)
    booked = await admin_client.post(
        f"{API}/opd/appointments",
        json={
            "slot_id": slot_id,
            "patient_id": patient["id"],
            "reason": "Controllo cardiologico annuale",
        },
    )
    assert booked.status_code == 201, booked.text
    appointment_id = booked.json()["id"]
    assert booked.json()["status"] == "SCHEDULED"
    assert booked.json()["reason"] == "Controllo cardiologico annuale"

    duplicate = await admin_client.post(
        f"{API}/opd/appointments",
        json={"slot_id": slot_id, "patient_id": patient["id"]},
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "opd.slot_not_free"

    checked = await admin_client.post(
        f"{API}/opd/appointments/{appointment_id}/check-in"
    )
    assert checked.status_code == 200, checked.text
    assert checked.json()["status"] == "CHECKED_IN"
    assert checked.json()["ticket"]["number"] == 1

    queue = await admin_client.get(f"{API}/opd/queue")
    assert queue.status_code == 200
    assert [row["appointment_id"] for row in queue.json()] == [appointment_id]

    visit = await admin_client.post(
        f"{API}/opd/visits",
        json={"appointment_id": appointment_id, "anamnesis": "Asintomatica"},
    )
    assert visit.status_code == 201, visit.text
    visit_id = visit.json()["id"]
    assert visit.json()["chart_number"] == patient["chart_number"]

    location = await admin_client.get(f"{API}/patients/{patient['id']}/status")
    assert location.json()["location_type"] == "IN_OUTPATIENT"

    prescription = await admin_client.post(
        f"{API}/opd/visits/{visit_id}/prescriptions",
        json={
            "kind": "DRUG",
            "payload": {"drug": "Ramipril 5 mg", "schedule": "1 al giorno"},
        },
    )
    assert prescription.status_code == 201, prescription.text
    assert prescription.json()["payload"]["drug"] == "Ramipril 5 mg"
    prescriptions = await admin_client.get(
        f"{API}/opd/visits/{visit_id}/prescriptions"
    )
    assert len(prescriptions.json()) == 1

    follow_up = await admin_client.post(
        f"{API}/opd/visits/{visit_id}/follow-ups",
        json={
            "starts_at": (day + timedelta(days=180)).isoformat() + "T09:30:00",
            "reason": "Controllo a sei mesi",
        },
    )
    assert follow_up.status_code == 201, follow_up.text
    assert follow_up.json()["follow_up_of_visit_id"] == visit_id

    closed = await admin_client.post(
        f"{API}/opd/visits/{visit_id}/close",
        json={"diagnosis": "Ipertensione arteriosa controllata", "therapy": "Ramipril"},
    )
    assert closed.status_code == 200, closed.text
    assert closed.json()["ended_at"] is not None
    again = await admin_client.post(
        f"{API}/opd/visits/{visit_id}/close",
        json={"diagnosis": "Doppia chiusura"},
    )
    assert again.status_code == 409

    after = await admin_client.get(f"{API}/patients/{patient['id']}/status")
    assert after.json()["location_type"] == "NONE"
    queue_after = await admin_client.get(f"{API}/opd/queue")
    assert queue_after.json() == []
    agenda_after = await admin_client.get(
        f"{API}/opd/agenda", params={"date": day.isoformat(), "clinic_id": clinic_id}
    )
    assert agenda_after.json()[0]["appointment_status"] == "COMPLETED"

    cancelled_slot = await admin_client.patch(
        f"{API}/opd/slots/{slots.json()[1]['id']}", json={"status": "BLOCKED"}
    )
    assert cancelled_slot.status_code == 200
    deleted_slot = await admin_client.delete(f"{API}/opd/slots/{slots.json()[2]['id']}")
    assert deleted_slot.status_code == 200
    assert deleted_slot.json()["status"] == "CANCELLED"

    await user_factory("tecnico.opd", ["lab_technician"])
    from tests.support import USER_PASSWORD, login, make_client

    technician = make_client(app)
    try:
        await login(technician, username="tecnico.opd", password=USER_PASSWORD)
        forbidden = await technician.post(
            f"{API}/opd/clinics", json={"code": "NOPE", "name_key": "opd.nope"}
        )
        assert forbidden.status_code == 403
    finally:
        await technician.aclose()
