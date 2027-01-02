# SPDX-License-Identifier: AGPL-3.0-or-later
"""Blocco operatorio: seduta, lista operatoria, check-list, registro, chiusura."""

from __future__ import annotations

from datetime import date
from typing import Any
from uuid import uuid4

import httpx

from tests.support import API


async def create_patient(client: httpx.AsyncClient) -> dict[str, Any]:
    response = await client.post(
        f"{API}/patients",
        json={
            "last_name": f"Chirurgia {uuid4().hex[:6]}",
            "first_name": "Luca",
            "birth_date": "1980-03-15",
            "sex": "M",
            "birth_place": "Catania",
            "fiscal_code": None,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def test_surgery_flow(admin_client: httpx.AsyncClient) -> None:
    client = admin_client
    patient = await create_patient(client)

    session = await client.post(
        f"{API}/surgery/sessions", json={"session_date": date.today().isoformat()}
    )
    assert session.status_code == 201, session.text
    session_body = session.json()
    assert session_body["status"] == "PLANNED"
    session_id = session_body["id"]

    created = await client.post(
        f"{API}/surgery/sessions/{session_id}/procedures",
        json={
            "patient_id": patient["id"],
            "procedure_code": "451201",
            "procedure_name": "Colecistectomia videolaparoscopica",
            "urgency": "ELECTIVE",
            "anesthesia_type": "GENERAL",
            "asa_class": 2,
            "scheduled_at": date.today().isoformat() + "T08:30:00",
        },
    )
    assert created.status_code == 201, created.text
    procedure = created.json()
    assert procedure["status"] == "PLANNED"
    procedure_id = procedure["id"]

    bad_start = await client.post(f"{API}/surgery/procedures/{procedure_id}/complete", json={})
    assert bad_start.status_code == 409

    started_early = await client.post(f"{API}/surgery/procedures/{procedure_id}/start")
    assert started_early.status_code == 200, started_early.text
    assert started_early.json()["status"] == "IN_PROGRESS"

    late_sign_in = await client.post(
        f"{API}/surgery/procedures/{procedure_id}/checklist", json={"phase": "SIGN_IN"}
    )
    assert late_sign_in.status_code == 409

    # Nuovo intervento: la check-list si fa nell'ordine giusto.
    second = await client.post(
        f"{API}/surgery/sessions/{session_id}/procedures",
        json={
            "patient_id": patient["id"],
            "procedure_name": "Appendicectomia",
            "urgency": "URGENT",
            "anesthesia_type": "SPINAL",
        },
    )
    assert second.status_code == 201, second.text
    second_id = second.json()["id"]

    sign_in = await client.post(
        f"{API}/surgery/procedures/{second_id}/checklist", json={"phase": "SIGN_IN"}
    )
    assert sign_in.status_code == 200, sign_in.text
    assert sign_in.json()["sign_in_at"] is not None
    duplicate = await client.post(
        f"{API}/surgery/procedures/{second_id}/checklist", json={"phase": "SIGN_IN"}
    )
    assert duplicate.status_code == 409

    out_of_order = await client.post(
        f"{API}/surgery/procedures/{second_id}/checklist", json={"phase": "SIGN_OUT"}
    )
    assert out_of_order.status_code == 409

    started = await client.post(f"{API}/surgery/procedures/{second_id}/start")
    assert started.status_code == 200
    time_out = await client.post(
        f"{API}/surgery/procedures/{second_id}/checklist", json={"phase": "TIME_OUT"}
    )
    assert time_out.status_code == 200, time_out.text

    # Senza SIGN_OUT il completamento è rifiutato.
    complete_early = await client.post(
        f"{API}/surgery/procedures/{second_id}/complete", json={"report": "Reperti regolari."}
    )
    assert complete_early.status_code == 409

    sign_out = await client.post(
        f"{API}/surgery/procedures/{second_id}/checklist", json={"phase": "SIGN_OUT"}
    )
    assert sign_out.status_code == 200, sign_out.text

    completed = await client.post(
        f"{API}/surgery/procedures/{second_id}/complete",
        json={
            "report": "Appendicite acuta, appendice asportata.",
            "specimens_count": 1,
            "blood_loss_ml": 50,
            "anesthesia_notes": "Anestesia spinale ben tollerata.",
        },
    )
    assert completed.status_code == 200, completed.text
    body = completed.json()
    assert body["status"] == "COMPLETED"
    assert body["ended_at"] is not None
    assert body["specimens_count"] == 1
    assert body["blood_loss_ml"] == 50
    assert body["anesthesia_notes"] == "Anestesia spinale ben tollerata."

    updated = await client.put(
        f"{API}/surgery/procedures/{second_id}/record", json={"asa_class": 3}
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["asa_class"] == 3

    short_reason = await client.post(
        f"{API}/surgery/procedures/{procedure_id}/cancel", json={"reason": "no"}
    )
    assert short_reason.status_code == 400
    cancelled = await client.post(
        f"{API}/surgery/procedures/{procedure_id}/cancel",
        json={"reason": "Paziente non digiuno"},
    )
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["status"] == "CANCELLED"
    assert cancelled.json()["cancel_reason"] == "Paziente non digiuno"

    detail = await client.get(f"{API}/surgery/sessions/{session_id}")
    assert detail.status_code == 200, detail.text
    data = detail.json()
    assert data["status"] == "IN_PROGRESS"
    assert len(data["procedures"]) == 2

    closed = await client.post(f"{API}/surgery/sessions/{session_id}/close")
    assert closed.status_code == 200, closed.text
    assert closed.json()["status"] == "CLOSED"
    assert closed.json()["end_at"] is not None

    sessions = await client.get(
        f"{API}/surgery/sessions", params={"on_date": date.today().isoformat()}
    )
    assert sessions.status_code == 200
    assert any(row["id"] == session_id for row in sessions.json())


async def test_surgery_open_session_cannot_close(admin_client: httpx.AsyncClient) -> None:
    client = admin_client
    patient = await create_patient(client)
    session = await client.post(f"{API}/surgery/sessions", json={})
    assert session.status_code == 201
    session_id = session.json()["id"]
    scheduled = await client.post(
        f"{API}/surgery/sessions/{session_id}/procedures",
        json={"patient_id": patient["id"], "procedure_name": "Ernioplastica inguinale"},
    )
    assert scheduled.status_code == 201
    refused = await client.post(f"{API}/surgery/sessions/{session_id}/close")
    assert refused.status_code == 409
    assert refused.json()["error"]["params"]["count"] == 1
    missing = await client.get(f"{API}/surgery/procedures/does-not-exist")
    assert missing.status_code == 404
