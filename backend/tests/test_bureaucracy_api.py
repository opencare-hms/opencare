# SPDX-License-Identifier: AGPL-3.0-or-later
"""Protocollo, flussi SDO/PS, notifiche, archivio e retention."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any
from uuid import uuid4

import httpx
from sqlalchemy import select

from opencare.core.ids import new_ulid
from opencare.core.timeutil import utcnow
from opencare.db.models import Admission, Encounter, User
from tests.support import API


async def create_patient(client: httpx.AsyncClient) -> dict[str, Any]:
    response = await client.post(
        f"{API}/patients",
        json={
            "last_name": f"Buro {uuid4().hex[:6]}",
            "first_name": "Elena",
            "birth_date": "1974-06-12",
            "sex": "F",
            "birth_place": "Avola",
            "fiscal_code": None,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def issue_document(client: httpx.AsyncClient, patient_id: str) -> dict[str, Any]:
    created = await client.post(
        f"{API}/documents",
        json={
            "patient_id": patient_id,
            "template_code": "CONSENSO_INFORMATO",
            "kind": "CONSENT",
            "data": {"procedure": "Ecografia addome completo"},
        },
    )
    assert created.status_code == 201, created.text
    document_id = created.json()["document"]["id"]
    issued = await client.post(f"{API}/documents/{document_id}/issue")
    assert issued.status_code == 200, issued.text
    return issued.json()


async def test_protocol_register_and_sequences(admin_client: httpx.AsyncClient) -> None:
    patient = await create_patient(admin_client)
    issued = await issue_document(admin_client, patient["id"])
    protocol = issued["document"]["protocol_number"]
    year = utcnow().year

    register = await admin_client.get(
        f"{API}/protocol/register", params={"year": year, "scope": "DOCUMENT"}
    )
    assert register.status_code == 200, register.text
    entries = register.json()
    assert [item["formatted_number"] for item in entries] == [protocol]
    assert entries[0]["chart_number"] == patient["chart_number"]
    assert entries[0]["registered_by_username"] == "admin"

    exported = await admin_client.get(
        f"{API}/protocol/register/export", params={"year": year}
    )
    assert exported.status_code == 200
    assert exported.headers["content-type"].startswith("text/csv")
    assert protocol in exported.text
    assert len(exported.headers["x-content-sha256"]) == 64

    sequences = await admin_client.get(f"{API}/protocol/sequences")
    assert sequences.status_code == 200
    document_sequence = next(
        item for item in sequences.json() if item["scope"] == "DOCUMENT"
    )
    behind = await admin_client.patch(
        f"{API}/protocol/sequences/{document_sequence['id']}",
        json={"next_value": 1, "reason": "Tentativo di riavvolgere la numerazione"},
    )
    assert behind.status_code == 422
    assert behind.json()["error"]["code"] == "protocol.next_value_behind_register"

    updated = await admin_client.patch(
        f"{API}/protocol/sequences/{document_sequence['id']}",
        json={"next_value": 50, "prefix": "DOC", "reason": "Ripartenza numerazione annuale"},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["next_value"] == 50


async def test_sdo_flow_blocking_errors_and_close(
    admin_client: httpx.AsyncClient, app
) -> None:
    patient = await create_patient(admin_client)
    today = date.today()
    async with app.state.db.session() as session:
        admin_id = await session.scalar(select(User.id).where(User.username == "admin"))
        assert admin_id is not None
        encounter = Encounter(
            id=new_ulid(),
            patient_id=patient["id"],
            type="INPATIENT",
            started_at=datetime.combine(today, datetime.min.time()),
            created_by=admin_id,
        )
        session.add(encounter)
        await session.flush()
        admission = Admission(
            id=new_ulid(),
            encounter_id=encounter.id,
            admission_type="ORDINARY",
            admitted_at=datetime.combine(today, datetime.min.time()),
            discharged_at=utcnow(),
            los_days=1,
            created_by=admin_id,
        )
        session.add(admission)
        await session.commit()

    built = await admin_client.post(
        f"{API}/flows/SDO/build",
        json={
            "period_start": today.isoformat(),
            "period_end": today.isoformat(),
            "format": "CSV",
        },
    )
    assert built.status_code == 201, built.text
    detail = built.json()
    assert detail["export"]["records_count"] == 1
    assert detail["export"]["errors_count"] == 2
    assert {issue["code"] for issue in detail["issues"]} == {
        "flow.sdo.diagnosis_missing",
        "flow.sdo.discharge_type_missing",
    }
    assert detail["items"][0]["valid"] is False

    blocked = await admin_client.post(
        f"{API}/flows/exports/{detail['export']['id']}/validate"
    )
    assert blocked.status_code == 409
    assert blocked.json()["error"]["code"] == "flow.errors_blocking"

    empty = await admin_client.post(
        f"{API}/flows/ER_ACCESSI/build",
        json={
            "period_start": "2001-01-01",
            "period_end": "2001-01-31",
            "format": "XML",
        },
    )
    assert empty.status_code == 201, empty.text
    export_id = empty.json()["export"]["id"]
    validated = await admin_client.post(f"{API}/flows/exports/{export_id}/validate")
    assert validated.status_code == 200, validated.text
    closed = await admin_client.post(f"{API}/flows/exports/{export_id}/close")
    assert closed.status_code == 200
    download = await admin_client.get(f"{API}/flows/exports/{export_id}/download")
    assert download.status_code == 200
    assert download.headers["content-type"].startswith("application/xml")

    vaccinations = await admin_client.post(
        f"{API}/flows/VACCINAZIONI/build",
        json={"period_start": "2026-01-01", "period_end": "2026-01-31"},
    )
    assert vaccinations.status_code == 201
    assert vaccinations.json()["export"]["flow_type"] == "VACCINAZIONI"
    assert vaccinations.json()["items"] == []


async def test_notifications_deadlines_archive_and_retention(
    admin_client: httpx.AsyncClient, app, user_factory
) -> None:
    patient = await create_patient(admin_client)
    created = await admin_client.post(
        f"{API}/notifications",
        json={
            "patient_id": patient["id"],
            "kind": "INFECTIOUS_DISEASE",
            "disease_code": "A09",
            "recipient": "ASL — Servizio di igiene pubblica",
            "notes": "Notifica entro 48 ore",
        },
    )
    assert created.status_code == 201, created.text
    notification = created.json()
    assert notification["status"] == "DRAFT"
    assert notification["deadline_at"] is not None
    assert notification["notes"] == "Notifica entro 48 ore"

    deadlines = await admin_client.get(
        f"{API}/compliance/deadlines", params={"status": "OPEN"}
    )
    assert deadlines.status_code == 200
    assert [item["reference_id"] for item in deadlines.json()] == [notification["id"]]

    sent = await admin_client.patch(
        f"{API}/notifications/{notification['id']}", json={"status": "SENT"}
    )
    assert sent.status_code == 200
    acknowledged = await admin_client.patch(
        f"{API}/notifications/{notification['id']}", json={"status": "ACKNOWLEDGED"}
    )
    assert acknowledged.status_code == 200
    deadline_id = deadlines.json()[0]["id"]
    closed_deadlines = await admin_client.get(
        f"{API}/compliance/deadlines", params={"status": "DONE"}
    )
    assert [item["id"] for item in closed_deadlines.json()] == [deadline_id]

    rule = await admin_client.post(
        f"{API}/retention-rules",
        json={
            "category": "DOC",
            "retention_years": 1,
            "disposal_action": "REVIEW",
            "requires_approval": True,
        },
    )
    assert rule.status_code == 201, rule.text
    tag = await admin_client.post(f"{API}/archive/tags", json={"code": "consenso"})
    assert tag.status_code == 201, tag.text

    item = await admin_client.post(
        f"{API}/archive/items",
        json={
            "title": "Consenso informato scaduto",
            "category": "DOC",
            "patient_id": patient["id"],
            "retain_until": "2020-01-01",
        },
    )
    assert item.status_code == 201, item.text
    assert item.json()["retention_rule_id"] == rule.json()["id"]
    linked = await admin_client.post(
        f"{API}/archive/items/{item.json()['id']}/tags",
        json={"tags": ["consenso"]},
    )
    assert linked.status_code == 200
    search = await admin_client.get(
        f"{API}/archive/search", params={"q": "Consenso", "tag": "consenso"}
    )
    assert search.status_code == 200
    assert [row["id"] for row in search.json()] == [item.json()["id"]]

    pending = await admin_client.post(f"{API}/retention/run", json={"approved": False})
    assert pending.status_code == 200, pending.text
    assert pending.json()["pending_disposal"] == 1
    assert pending.json()["disposed"] == 0

    disposed = await admin_client.post(f"{API}/retention/run", json={"approved": True})
    assert disposed.status_code == 200
    assert disposed.json()["disposed"] == 1
    listed = await admin_client.get(
        f"{API}/archive/items", params={"status": "DISPOSED"}
    )
    assert [row["id"] for row in listed.json()] == [item.json()["id"]]

    await user_factory("tecnico.buro", ["lab_technician"])
    from tests.support import USER_PASSWORD, login, make_client

    technician = make_client(app)
    try:
        await login(technician, username="tecnico.buro", password=USER_PASSWORD)
        forbidden = await technician.get(f"{API}/protocol/register")
        assert forbidden.status_code == 403
    finally:
        await technician.aclose()
