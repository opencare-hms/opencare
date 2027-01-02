# SPDX-License-Identifier: AGPL-3.0-or-later
"""Screening oncologici: programmi, inviti, solleciti, esiti, esclusioni, indicatori."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any
from uuid import uuid4

import httpx

from tests.support import API


async def create_patient(
    client: httpx.AsyncClient, *, sex: str = "F", birth_date: str = "1976-06-01"
) -> dict[str, Any]:
    response = await client.post(
        f"{API}/patients",
        json={
            "last_name": f"Screening {uuid4().hex[:6]}",
            "first_name": "Marta",
            "birth_date": birth_date,
            "sex": sex,
            "birth_place": "Catania",
            "fiscal_code": None,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def create_program(client: httpx.AsyncClient) -> dict[str, Any]:
    response = await client.post(
        f"{API}/screening/programs",
        json={
            "code": f"MX{uuid4().hex[:5]}".upper(),
            "name": "Screening mammografico",
            "kind": "MAMMOGRAPHY",
            "target_sex": "F",
            "age_min": 45,
            "age_max": 74,
            "interval_months": 24,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def test_screening_flow_and_indicators(admin_client: httpx.AsyncClient) -> None:
    client = admin_client
    first = await create_patient(client)
    second = await create_patient(client)
    await create_patient(client, sex="M", birth_date="1976-06-01")
    await create_patient(client, sex="F", birth_date="2005-06-01")

    program = await create_program(client)
    duplicate = await client.post(
        f"{API}/screening/programs",
        json={"code": program["code"], "name": "Doppio", "kind": "MAMMOGRAPHY"},
    )
    assert duplicate.status_code == 409

    detail = await client.get(f"{API}/screening/programs/{program['id']}")
    assert detail.status_code == 200
    assert detail.json()["target_population"] == 2

    generated = await client.post(
        f"{API}/screening/programs/{program['id']}/invitations/generate", json={"max_new": 50}
    )
    assert generated.status_code == 201, generated.text
    assert generated.json()["created"] == 2

    again = await client.post(
        f"{API}/screening/programs/{program['id']}/invitations/generate", json={"max_new": 50}
    )
    assert again.json()["created"] == 0

    invitations = await client.get(
        f"{API}/screening/invitations", params={"program_id": program["id"]}
    )
    assert invitations.status_code == 200
    rows = invitations.json()
    assert len(rows) == 2
    assert {row["status"] for row in rows} == {"PLANNED"}
    by_patient = {row["patient_id"]: row for row in rows}
    assert set(by_patient) == {first["id"], second["id"]}

    first_inv = by_patient[first["id"]]["id"]
    sent = await client.post(f"{API}/screening/invitations/{first_inv}/send")
    assert sent.status_code == 200, sent.text
    assert sent.json()["status"] == "SENT"
    assert sent.json()["sent_on"] is not None

    reminded = await client.post(f"{API}/screening/invitations/{first_inv}/remind")
    assert reminded.status_code == 200
    assert reminded.json()["remind_count"] == 1

    booked = await client.post(
        f"{API}/screening/invitations/{first_inv}/book",
        json={"appointment_at": (date.today() + timedelta(days=7)).isoformat() + "T09:00:00"},
    )
    assert booked.status_code == 200, booked.text
    assert booked.json()["status"] == "BOOKED"

    positive = await client.post(
        f"{API}/screening/invitations/{first_inv}/outcome",
        json={"outcome": "POSITIVE", "notes": "Sospetto nodulo: invio a secondo livello."},
    )
    assert positive.status_code == 200, positive.text
    body = positive.json()
    assert body["status"] == "PERFORMED"
    assert body["second_level_required"] is True
    assert body["closed_at"] is None

    closed_attempt = await client.post(
        f"{API}/screening/invitations/{first_inv}/outcome", json={"outcome": "NEGATIVE"}
    )
    assert closed_attempt.status_code == 409

    second_level = await client.post(
        f"{API}/screening/invitations/{first_inv}/second-level", json={"outcome": "BENIGN"}
    )
    assert second_level.status_code == 200, second_level.text
    assert second_level.json()["status"] == "CLOSED"
    assert second_level.json()["second_level_outcome"] == "BENIGN"

    second_inv = by_patient[second["id"]]["id"]
    refused = await client.post(
        f"{API}/screening/invitations/{second_inv}/outcome", json={"outcome": "REFUSED"}
    )
    assert refused.status_code == 200, refused.text
    assert refused.json()["status"] == "REFUSED"

    indicators = await client.get(f"{API}/screening/programs/{program['id']}/indicators")
    assert indicators.status_code == 200, indicators.text
    data = indicators.json()
    assert data["target_population"] == 2
    assert data["invitations_total"] == 2
    assert data["invitations_sent"] == 2
    assert data["performed"] == 1
    assert data["refused"] == 1
    assert data["positive"] == 1
    assert data["second_level_required"] == 1
    assert data["second_level_done"] == 1
    assert data["adherence_percent"] == 50.0
    assert data["extension_percent"] == 100.0


async def test_screening_exclusions(admin_client: httpx.AsyncClient) -> None:
    client = admin_client
    program = await create_program(client)
    patient = await create_patient(client)

    temporary = await client.post(
        f"{API}/screening/exclusions",
        json={
            "program_id": program["id"],
            "patient_id": patient["id"],
            "kind": "TEMPORARY",
            "reason": "Pap test recente",
            "starts_on": date.today().isoformat(),
            "ends_on": (date.today() + timedelta(days=365)).isoformat(),
        },
    )
    assert temporary.status_code == 201, temporary.text
    assert temporary.json()["active"] is True

    overlapping = await client.post(
        f"{API}/screening/exclusions",
        json={
            "program_id": program["id"],
            "patient_id": patient["id"],
            "kind": "TEMPORARY",
            "ends_on": (date.today() + timedelta(days=730)).isoformat(),
        },
    )
    assert overlapping.status_code == 409

    permanent_with_end = await client.post(
        f"{API}/screening/exclusions",
        json={
            "program_id": program["id"],
            "patient_id": patient["id"],
            "kind": "PERMANENT",
            "ends_on": (date.today() + timedelta(days=365)).isoformat(),
        },
    )
    assert permanent_with_end.status_code == 422

    excluded = await client.post(
        f"{API}/screening/programs/{program['id']}/invitations/generate", json={"max_new": 50}
    )
    assert excluded.status_code == 201
    assert excluded.json()["created"] == 0
    assert excluded.json()["skipped_excluded"] == 1

    rows = await client.get(
        f"{API}/screening/exclusions",
        params={"program_id": program["id"], "active_only": True},
    )
    assert rows.status_code == 200
    assert len(rows.json()) == 1
    assert rows.json()[0]["patient_id"] == patient["id"]

    second_patient = await create_patient(client)
    permanent = await client.post(
        f"{API}/screening/exclusions",
        json={
            "program_id": program["id"],
            "patient_id": second_patient["id"],
            "kind": "PERMANENT",
            "reason": "Mastectomia bilaterale",
        },
    )
    assert permanent.status_code == 201, permanent.text
    assert permanent.json()["ends_on"] is None
    assert permanent.json()["active"] is True
