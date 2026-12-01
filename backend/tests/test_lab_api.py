# SPDX-License-Identifier: AGPL-3.0-or-later
"""Laboratorio: catalogo, flusso richiesta, flag, serie storiche e imaging."""

from __future__ import annotations

from typing import Any
from uuid import uuid4

import httpx
from sqlalchemy import select

from opencare.core.ids import new_ulid
from opencare.core.timeutil import utcnow
from opencare.db.models import Encounter, User
from tests.support import API

PNG_1PX = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGA"
    "hKmMIQAAAABJRU5ErkJggg=="
)


async def create_patient(client: httpx.AsyncClient) -> dict[str, Any]:
    response = await client.post(
        f"{API}/patients",
        json={
            "last_name": f"Lab {uuid4().hex[:6]}",
            "first_name": "Paolo",
            "birth_date": "1972-01-30",
            "sex": "M",
            "birth_place": "Lentini",
            "fiscal_code": None,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def create_encounter(app, patient_id: str) -> str:
    async with app.state.db.session() as session:
        admin_id = await session.scalar(select(User.id).where(User.username == "admin"))
        encounter = Encounter(
            id=new_ulid(),
            patient_id=patient_id,
            type="OUTPATIENT",
            started_at=utcnow(),
            created_by=admin_id,
        )
        session.add(encounter)
        await session.commit()
        return encounter.id


async def test_lab_workflow_flags_and_series(
    admin_client: httpx.AsyncClient, app, user_factory
) -> None:
    test = await admin_client.post(
        f"{API}/lab/tests",
        json={
            "code": "GLU",
            "name_key": "lab.test.glucose",
            "specimen": "SANGUE",
            "unit": "mg/dL",
            "result_type": "NUMERIC",
        },
    )
    assert test.status_code == 201, test.text
    test_id = test.json()["id"]
    reference = await admin_client.post(
        f"{API}/lab/tests/{test_id}/ranges",
        json={"low": 70, "high": 110, "critical_high": 300, "unit": "mg/dL"},
    )
    assert reference.status_code == 201, reference.text
    ranges = await admin_client.get(f"{API}/lab/tests/{test_id}/ranges")
    assert len(ranges.json()) == 1

    patient = await create_patient(admin_client)
    encounter_id = await create_encounter(app, patient["id"])
    created = await admin_client.post(
        f"{API}/lab/requests",
        json={
            "encounter_id": encounter_id,
            "kind": "LAB",
            "priority": "STAT",
            "lab_test_ids": [test_id],
            "clinical_question": "Controllo glicemia",
        },
    )
    assert created.status_code == 201, created.text
    request_id = created.json()["request"]["id"]
    item_id = created.json()["items"][0]["item_id"]
    assert created.json()["request"]["status"] == "REQUESTED"

    worklist = await admin_client.get(f"{API}/lab/requests", params={"kind": "LAB"})
    assert worklist.status_code == 200
    assert worklist.json()[0]["id"] == request_id

    accepted = await admin_client.post(f"{API}/lab/requests/{request_id}/accept")
    assert accepted.status_code == 200, accepted.text
    collected = await admin_client.post(
        f"{API}/lab/requests/{request_id}/collect", json={"notes": "Prelievo venoso"}
    )
    assert collected.status_code == 200, collected.text
    assert collected.json()["items"][0]["specimen_barcode"]

    premature = await admin_client.post(f"{API}/lab/requests/{request_id}/validate")
    assert premature.status_code == 409
    assert premature.json()["error"]["code"] == "lab.results_incomplete"

    resulted = await admin_client.post(
        f"{API}/lab/requests/{request_id}/results",
        json={"results": [{"item_id": item_id, "value_numeric": 150}]},
    )
    assert resulted.status_code == 200, resulted.text
    assert resulted.json()["request"]["status"] == "RESULTED"
    result = resulted.json()["items"][0]["result"]
    assert result["flag"] == "HIGH"
    assert float(result["reference_snapshot"]["high"]) == 110.0

    validated = await admin_client.post(f"{API}/lab/requests/{request_id}/validate")
    assert validated.status_code == 200, validated.text
    assert validated.json()["items"][0]["result"]["validated_at"] is not None

    series = await admin_client.get(
        f"{API}/lab/results/series",
        params={"patient_id": patient["id"], "test_code": "GLU"},
    )
    assert series.status_code == 200
    assert len(series.json()) == 1
    assert series.json()[0]["flag"] == "HIGH"

    second = await admin_client.post(
        f"{API}/lab/requests",
        json={
            "encounter_id": encounter_id,
            "kind": "LAB",
            "lab_test_ids": [test_id],
        },
    )
    cancelled = await admin_client.post(
        f"{API}/lab/requests/{second.json()['request']['id']}/cancel",
        json={"reason": "Richiesta duplicata, annullata dal laboratorio"},
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["request"]["status"] == "CANCELLED"

    study = await admin_client.post(
        f"{API}/imaging/studies",
        json={"encounter_id": encounter_id, "modality": "CT", "body_part": "Torace"},
    )
    assert study.status_code == 201, study.text
    study_id = study.json()["id"]
    attachment = await admin_client.post(
        f"{API}/imaging/studies/{study_id}/attachments",
        json={"content_base64": PNG_1PX, "filename": "torace.png"},
    )
    assert attachment.status_code == 201, attachment.text
    assert attachment.json()["media_type"] == "image/png"
    detail = await admin_client.get(f"{API}/imaging/studies/{study_id}")
    assert detail.status_code == 200
    assert len(detail.json()["attachments"]) == 1
    assert detail.json()["patient"]["chart_number"] == patient["chart_number"]

    await user_factory("infermiere.lab", ["ward_nurse"])
    from tests.support import USER_PASSWORD, login, make_client

    nurse = make_client(app)
    try:
        await login(nurse, username="infermiere.lab", password=USER_PASSWORD)
        forbidden = await nurse.post(
            f"{API}/lab/tests", json={"code": "NOPE", "name_key": "lab.nope"}
        )
        assert forbidden.status_code == 403
    finally:
        await nurse.aclose()
