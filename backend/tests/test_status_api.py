# SPDX-License-Identifier: AGPL-3.0-or-later
"""Stato generale del paziente e ricerca "dov'è ora"."""

from __future__ import annotations

from datetime import timedelta
from typing import Any
from uuid import uuid4

import httpx
from sqlalchemy import select

from opencare.core.timeutil import utcnow
from opencare.db.models import (
    Department,
    PatientAlert,
    PatientStatus,
    PatientStatusHistory,
    User,
)
from tests.support import API


async def create_patient(client: httpx.AsyncClient) -> dict[str, Any]:
    response = await client.post(
        f"{API}/patients",
        json={
            "last_name": f"Stato {uuid4().hex[:6]}",
            "first_name": "Marco",
            "birth_date": "1968-02-19",
            "sex": "M",
            "birth_place": "Catania",
            "fiscal_code": None,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def seed_location(app, patient_id: str) -> str:
    async with app.state.db.session() as session:
        department = await session.scalar(select(Department).order_by(Department.code))
        admin_id = await session.scalar(select(User.id).where(User.username == "admin"))
        assert department is not None and admin_id is not None
        now = utcnow()
        session.add(
            PatientStatus(
                patient_id=patient_id,
                location_type="ADMITTED",
                department_id=department.id,
                clinical_condition="OBSERVATION",
            )
        )
        session.add(
            PatientStatusHistory(
                patient_id=patient_id,
                location_type="ADMITTED",
                department_id=department.id,
                clinical_condition="OBSERVATION",
                source_event="admission.created",
                from_at=now - timedelta(hours=2),
            )
        )
        session.add(
            PatientAlert(
                patient_id=patient_id,
                kind="ALLERGY",
                severity="HIGH",
                description_enc="Allergia alla penicillina",
                active_from=now - timedelta(days=30),
                created_by=admin_id,
            )
        )
        await session.commit()
        return department.id


async def test_board_locate_events_and_history(admin_client: httpx.AsyncClient, app) -> None:
    patient = await create_patient(admin_client)
    department_id = await seed_location(app, patient["id"])

    board = await admin_client.get(f"{API}/status/board")
    assert board.status_code == 200, board.text
    payload = board.json()
    entry = next(item for item in payload["patients"] if item["patient_id"] == patient["id"])
    assert entry["location_type"] == "ADMITTED"
    assert entry["department_id"] == department_id
    assert entry["alerts"][0]["kind"] == "ALLERGY"
    assert payload["by_location"]["ADMITTED"] >= 1

    located = await admin_client.get(
        f"{API}/status/locate", params={"q": patient["chart_number"]}
    )
    assert located.status_code == 200, located.text
    assert located.json()["matches"][0]["patient_id"] == patient["id"]

    history = await admin_client.get(
        f"{API}/patients/{patient['id']}/status/history"
    )
    assert history.status_code == 200, history.text
    assert [row["source_event"] for row in history.json()] == ["admission.created"]
    current = await admin_client.get(f"{API}/patients/{patient['id']}/status")
    assert current.status_code == 200
    assert current.json()["location_type"] == "ADMITTED"

    events = await admin_client.get(f"{API}/status/events")
    assert events.status_code == 200
    ids = [row["patient_id"] for row in events.json()]
    assert patient["id"] in ids

    future = (utcnow() + timedelta(days=1)).isoformat() + "Z"
    empty = await admin_client.get(f"{API}/status/events", params={"since": future})
    assert empty.status_code == 200
    assert patient["id"] not in [row["patient_id"] for row in empty.json()]


async def test_manual_override_is_traced(
    admin_client: httpx.AsyncClient, app, user_factory
) -> None:
    patient = await create_patient(admin_client)
    await seed_location(app, patient["id"])

    short = await admin_client.put(
        f"{API}/patients/{patient['id']}/status",
        json={"location_type": "IN_OUTPATIENT", "reason": "breve"},
    )
    assert short.status_code == 400

    wrong_location = await admin_client.put(
        f"{API}/patients/{patient['id']}/status",
        json={"location_type": "IN_SPACE", "reason": "Correzione del luogo corrente"},
    )
    assert wrong_location.status_code == 422
    assert wrong_location.json()["error"]["code"] == "patient.location_invalid"

    overridden = await admin_client.put(
        f"{API}/patients/{patient['id']}/status",
        json={
            "location_type": "IN_OUTPATIENT",
            "clinical_condition": "STABLE",
            "reason": "Paziente in ambulatorio secondo il registro di reparto",
        },
    )
    assert overridden.status_code == 200, overridden.text
    assert overridden.json()["location_type"] == "IN_OUTPATIENT"

    history = await admin_client.get(
        f"{API}/patients/{patient['id']}/status/history"
    )
    assert history.json()[0]["source_event"] == "manual_override"
    current = await admin_client.get(f"{API}/patients/{patient['id']}/status")
    assert current.json()["location_type"] == "IN_OUTPATIENT"

    await user_factory("auditor.stato", ["readonly_auditor"])
    from tests.support import USER_PASSWORD, login, make_client

    auditor = make_client(app)
    try:
        await login(auditor, username="auditor.stato", password=USER_PASSWORD)
        forbidden = await auditor.get(f"{API}/status/board")
        assert forbidden.status_code == 403
    finally:
        await auditor.aclose()
