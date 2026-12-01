# SPDX-License-Identifier: AGPL-3.0-or-later
"""Integrazione HTTP del Pronto Soccorso: accettazione, triage, percorso, chiusura."""

from __future__ import annotations

from typing import Any
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from tests.support import API, USER_PASSWORD, login, make_client

PATIENT = {
    "last_name": "Da verificare",
    "first_name": "Test",
    "birth_date": "1975-06-06",
    "sex": "M",
    "birth_place": "Siracusa",
    "fiscal_code": None,
}


async def create_patient(client: httpx.AsyncClient) -> dict[str, Any]:
    suffix = uuid4().hex[:6]
    response = await client.post(
        f"{API}/patients",
        json={**PATIENT, "last_name": f"ER Paziente {suffix}"},
    )
    assert response.status_code == 201, response.text
    return response.json()


async def create_access(client: httpx.AsyncClient, **overrides: Any) -> dict[str, Any]:
    patient = await create_patient(client)
    payload = {
        "patient_id": patient["id"],
        "arrival_mode": "WALK_IN",
        "chief_complaint": "Dolore toracico atipico",
    }
    response = await client.post(f"{API}/er/accesses", json={**payload, **overrides})
    assert response.status_code == 201, response.text
    return response.json()


async def move(client: httpx.AsyncClient, access_id: str, target: str, **extra: Any) -> dict:
    response = await client.post(
        f"{API}/er/accesses/{access_id}/transitions",
        json={"to_state": target, **extra},
    )
    assert response.status_code == 200, response.text
    return response.json()


async def triaged(client: httpx.AsyncClient, **triage: Any) -> dict[str, Any]:
    access = await create_access(client)
    await move(client, access["id"], "WAITING_TRIAGE")
    response = await client.post(
        f"{API}/er/accesses/{access['id']}/triage",
        json={
            "code_assigned": "GREEN",
            "chief_complaint": "Rientro per dolore lombare",
            **triage,
        },
    )
    assert response.status_code == 201, response.text
    return {**access, "triage": response.json()}


def er_room(board: dict[str, Any], kind: str) -> dict[str, Any]:
    return next(room for room in board["rooms"] if room["kind"] == kind)


async def test_access_creation_numbering_and_idempotency(
    admin_client: httpx.AsyncClient,
) -> None:
    patient = await create_patient(admin_client)
    payload = {
        "patient_id": patient["id"],
        "arrival_mode": "AMBULANCE",
        "chief_complaint": "Dispnea improvvisa",
    }
    key = f"test-{uuid4().hex}"
    first = await admin_client.post(
        f"{API}/er/accesses", json=payload, headers={"Idempotency-Key": key}
    )
    assert first.status_code == 201, first.text
    body = first.json()
    assert body["access_number"].startswith("PS-")
    assert body["state"] == "REGISTERED"
    assert body["chart_number"] == patient["chart_number"]
    assert body["transitions"][0]["to_state"] == "REGISTERED"
    assert body["transitions"][0]["from_state"] is None

    replay = await admin_client.post(
        f"{API}/er/accesses", json=payload, headers={"Idempotency-Key": key}
    )
    assert replay.status_code == 200
    assert replay.headers["Idempotent-Replayed"] == "true"
    assert replay.json()["id"] == body["id"]

    listing = await admin_client.get(f"{API}/er/accesses", params={"open": True})
    assert listing.status_code == 200
    assert any(item["id"] == body["id"] for item in listing.json()["items"])

    board = await admin_client.get(f"{API}/er/board")
    assert board.status_code == 200
    assert any(item["id"] == body["id"] for item in board.json()["accesses"])


async def test_anonymous_access_creates_provisional_patient(
    admin_client: httpx.AsyncClient,
) -> None:
    response = await admin_client.post(
        f"{API}/er/accesses/anonymous",
        json={"arrival_mode": "AMBULANCE", "chief_complaint": "Paziente incosciente"},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["is_anonymous"] is True
    assert body["chart_number"].startswith("CART-")
    patient = await admin_client.get(f"{API}/patients/{body['patient_id']}")
    assert patient.json()["is_provisional"] is True
    assert patient.json()["provisional_code"].startswith("SCON-")


async def test_triage_suggestion_override_and_board(
    admin_client: httpx.AsyncClient,
) -> None:
    access = await create_access(admin_client)
    await move(admin_client, access["id"], "WAITING_TRIAGE")

    suggestion = await admin_client.get(
        f"{API}/er/accesses/{access['id']}/triage/suggestion",
        params={"spo2": 85, "systolic_bp": 105, "heart_rate": 98},
    )
    assert suggestion.status_code == 200, suggestion.text
    assert suggestion.json()["code"] == "ORANGE"
    assert "ipoossia" in suggestion.json()["matched_rules"]

    missing_reason = await admin_client.post(
        f"{API}/er/accesses/{access['id']}/triage",
        json={"code_assigned": "GREEN", "spo2": 85},
    )
    assert missing_reason.status_code == 422
    assert missing_reason.json()["error"]["code"] == "er.triage_override_reason_required"

    triage = await admin_client.post(
        f"{API}/er/accesses/{access['id']}/triage",
        json={
            "code_assigned": "ORANGE",
            "spo2": 85,
            "systolic_bp": 105,
            "heart_rate": 98,
            "override_reason": None,
        },
    )
    assert triage.status_code == 201, triage.text
    assert triage.json()["code_suggested"] == "ORANGE"
    assert triage.json()["sequence"] == 1

    board = (await admin_client.get(f"{API}/er/board")).json()
    item = next(row for row in board["accesses"] if row["id"] == access["id"])
    assert item["triage_code"] == "ORANGE"
    assert board["counts_by_color"]["ORANGE"] >= 1

    retriage = await admin_client.post(
        f"{API}/er/accesses/{access['id']}/retriage",
        json={
            "code_assigned": "GREEN",
            "spo2": 97,
            "override_reason": "Rivalutazione clinica migliorata",
        },
    )
    assert retriage.status_code == 201, retriage.text
    assert retriage.json()["sequence"] == 2

    history = await admin_client.get(f"{API}/er/accesses/{access['id']}/triage/history")
    assert [row["sequence"] for row in history.json()] == [1, 2]


async def test_full_care_path_and_discharge(
    admin_client: httpx.AsyncClient,
) -> None:
    access = await triaged(admin_client, code_assigned="GREEN")
    access_id = access["id"]
    await move(admin_client, access_id, "IN_VISIT")

    note = await admin_client.post(
        f"{API}/er/accesses/{access_id}/notes",
        json={"note_type": "MEDICAL", "body": "Visitato, dolore in regressions."},
    )
    assert note.status_code == 201, note.text
    note_id = note.json()["id"]

    correction = await admin_client.post(
        f"{API}/er/accesses/{access_id}/notes/{note_id}/correction",
        json={"body": "Rettifica: dolore in regressione parziale."},
    )
    assert correction.status_code == 201
    assert correction.json()["corrects_note_id"] == note_id

    blocked = await admin_client.post(
        f"{API}/er/accesses/{access_id}/transitions",
        json={"to_state": "IN_TREATMENT"},
    )
    assert blocked.status_code == 409
    assert blocked.json()["error"]["code"] == "er.treatment_record_required"

    medication = await admin_client.post(
        f"{API}/er/accesses/{access_id}/medications",
        json={"drug_name": "Paracetamolo", "dose": "1 g", "route": "EV"},
    )
    assert medication.status_code == 201, medication.text

    await move(admin_client, access_id, "IN_TREATMENT")

    consultation = await admin_client.post(
        f"{API}/er/accesses/{access_id}/consultations",
        json={"specialty": "Fisiatria"},
    )
    assert consultation.status_code == 201
    await move(admin_client, access_id, "WAITING_CONSULT")

    pending = await admin_client.post(
        f"{API}/er/accesses/{access_id}/transitions",
        json={"to_state": "IN_TREATMENT"},
    )
    assert pending.status_code == 409
    assert pending.json()["error"]["code"] == "er.consultation_pending"

    answered = await admin_client.patch(
        f"{API}/er/accesses/{access_id}/consultations/{consultation.json()['id']}",
        json={"outcome": "Nessuna indicazione fisiatrica urgente"},
    )
    assert answered.status_code == 200, answered.text
    await move(admin_client, access_id, "IN_TREATMENT")

    no_diagnosis = await admin_client.post(
        f"{API}/er/accesses/{access_id}/closure",
        json={"outcome": "DISCHARGED"},
    )
    assert no_diagnosis.status_code == 422
    assert no_diagnosis.json()["error"]["code"] == "er.closure_diagnosis_required"

    closure = await admin_client.post(
        f"{API}/er/accesses/{access_id}/closure",
        json={
            "outcome": "DISCHARGED",
            "diagnosis": "Lombalgia acuta senza segni di allarme",
            "icd10_code": "M54.5",
            "therapy": "Paracetamolo al bisogno",
            "discharge_instructions": "Riposo e controllo dal curante",
        },
    )
    assert closure.status_code == 201, closure.text
    assert closure.json()["ticket_due"] is True

    detail = await admin_client.get(f"{API}/er/accesses/{access_id}")
    assert detail.json()["state"] == "DISCHARGED"
    assert detail.json()["closure"]["outcome"] == "DISCHARGED"

    patient = await admin_client.get(f"{API}/patients/{access['patient_id']}")
    assert patient.json()["current_status"]["location_type"] == "DISCHARGED"

    with_ticket = await admin_client.get(f"{API}/er/accesses/{access_id}/closure")
    assert with_ticket.status_code == 200


async def test_notes_are_append_only(admin_client: httpx.AsyncClient, app) -> None:
    access = await create_access(admin_client)
    note = await admin_client.post(
        f"{API}/er/accesses/{access['id']}/notes",
        json={"body": "Prima valutazione infermieristica."},
    )
    assert note.status_code == 201

    async with app.state.db.session() as session:
        with pytest.raises(IntegrityError):
            await session.execute(
                text("UPDATE er_notes SET body_enc = 'x' WHERE id = :id"),
                {"id": note.json()["id"]},
            )
            await session.commit()


async def test_boarding_to_admission_links_adt(
    admin_client: httpx.AsyncClient,
) -> None:
    access = await triaged(admin_client, code_assigned="GREEN")
    access_id = access["id"]
    board = await admin_client.get(f"{API}/adt/board")
    med = next(item for item in board.json() if item["code"] == "MED")

    await move(
        admin_client,
        access_id,
        "WAITING_ADMISSION",
        proposed_department_id=med["id"],
        reason="Necessita osservazione medica",
    )
    boarding = (await admin_client.get(f"{API}/er/board")).json()
    assert boarding["boarding_count"] == 1

    admission = await admin_client.post(
        f"{API}/adt/admissions",
        json={
            "patient_id": access["patient_id"],
            "department_id": med["id"],
            "admission_type": "FROM_ER",
            "er_access_id": access_id,
            "admitting_diagnosis": "Lombalgia con impotenza funzionale",
        },
    )
    assert admission.status_code == 201, admission.text

    admitted = await move(
        admin_client, access_id, "ADMITTED", admission_id=admission.json()["id"]
    )
    assert admitted["state"] == "ADMITTED"
    assert admitted["closed_at"] is not None

    patient = await admin_client.get(f"{API}/patients/{access['patient_id']}")
    assert patient.json()["current_status"]["location_type"] == "ADMITTED"

    leave = await admin_client.post(
        f"{API}/er/accesses/{access_id}/transitions", json={"to_state": "DISCHARGED"}
    )
    assert leave.status_code == 409


async def test_metrics_overcrowding_register_and_export(
    admin_client: httpx.AsyncClient,
) -> None:
    await triaged(admin_client, code_assigned="WHITE")

    metrics = await admin_client.get(f"{API}/er/metrics")
    assert metrics.status_code == 200, metrics.text
    assert metrics.json()["registered"] >= 1
    assert set(metrics.json()["color_mix"]) >= {"RED", "ORANGE", "GREEN", "WHITE"}

    crowding = await admin_client.get(f"{API}/er/overcrowding")
    assert crowding.status_code == 200
    assert crowding.json()["level"] in {"NORMAL", "BUSY", "OVERLOADED", "UNKNOWN"}
    assert crowding.json()["capacity"] > 0

    register = await admin_client.get(f"{API}/er/register")
    assert register.status_code == 200
    assert len(register.json()) >= 1

    export = await admin_client.get(f"{API}/er/register/export")
    assert export.status_code == 200
    assert export.headers["content-type"].startswith("text/csv")
    assert "numero;cartella" in export.text


async def test_er_permissions_are_enforced(app, user_factory) -> None:
    await user_factory("auditor.er", ["readonly_auditor"])
    async with make_client(app) as user_client:
        response = await login(
            user_client, username="auditor.er", password=USER_PASSWORD
        )
        assert response.status_code == 200, response.text

        assert (await user_client.get(f"{API}/er/board")).status_code == 403
        assert (await user_client.get(f"{API}/er/accesses")).status_code == 403
