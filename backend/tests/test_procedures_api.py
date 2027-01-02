# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prestazioni del ricovero: catalogo con oltre 1000 voci, registrazione e rimozione."""

from __future__ import annotations

from datetime import date
from typing import Any
from uuid import uuid4

import httpx

from tests.support import API


async def create_admission(client: httpx.AsyncClient) -> dict[str, Any]:
    patient_response = await client.post(
        f"{API}/patients",
        json={
            "last_name": f"Prestazioni {uuid4().hex[:6]}",
            "first_name": "Anna",
            "birth_date": "1975-06-10",
            "sex": "F",
            "birth_place": "Roma",
            "fiscal_code": None,
        },
    )
    assert patient_response.status_code == 201, patient_response.text
    patient = patient_response.json()
    departments = await client.get(f"{API}/reference/departments")
    assert departments.status_code == 200, departments.text
    department = next(row for row in departments.json() if row["code"] == "MED")
    admission = await client.post(
        f"{API}/adt/admissions",
        json={
            "patient_id": patient["id"],
            "department_id": department["id"],
            "admission_type": "ORDINARY",
        },
    )
    assert admission.status_code == 201, admission.text
    return admission.json()


async def test_catalog_has_at_least_1000_procedures(admin_client: httpx.AsyncClient) -> None:
    response = await admin_client.get(f"{API}/adt/procedures/catalog?limit=1")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["total"] >= 1000
    assert len(body["items"]) == 1
    assert body["items"][0]["code"]

    filtered = await admin_client.get(f"{API}/adt/procedures/catalog?category=LAB&limit=100")
    assert filtered.status_code == 200, filtered.text
    assert filtered.json()["total"] >= 100
    assert all(item["category"] == "LAB" for item in filtered.json()["items"])

    searched = await admin_client.get(f"{API}/adt/procedures/catalog?q=ecografia&limit=50")
    assert searched.status_code == 200, searched.text
    assert searched.json()["total"] > 0
    assert all("ecografia" in item["name"].lower() for item in searched.json()["items"])

    bad_category = await admin_client.get(
        f"{API}/adt/procedures/catalog?category=NOPE"
    )
    assert bad_category.status_code == 422


async def test_admission_procedures_add_list_remove(admin_client: httpx.AsyncClient) -> None:
    client = admin_client
    admission = await create_admission(client)
    admission_id = admission["id"]

    catalog = await client.get(f"{API}/adt/procedures/catalog?q=Ecografia%20addome&limit=1")
    assert catalog.status_code == 200, catalog.text
    item = catalog.json()["items"][0]

    created = await client.post(
        f"{API}/adt/admissions/{admission_id}/procedures",
        json={
            "procedure_id": item["id"],
            "performed_on": date.today().isoformat(),
            "quantity": 2,
            "notes": "Prestazione eseguita in reparto.",
        },
    )
    assert created.status_code == 201, created.text
    record = created.json()
    assert record["code"] == item["code"]
    assert record["quantity"] == 2
    assert record["notes"] == "Prestazione eseguita in reparto."

    listed = await client.get(f"{API}/adt/admissions/{admission_id}/procedures")
    assert listed.status_code == 200, listed.text
    rows = listed.json()
    assert len(rows) == 1
    assert rows[0]["id"] == record["id"]

    missing = await client.post(
        f"{API}/adt/admissions/{admission_id}/procedures",
        json={"procedure_id": "missing"},
    )
    assert missing.status_code == 404

    deleted = await client.delete(
        f"{API}/adt/admissions/{admission_id}/procedures/{record['id']}"
    )
    assert deleted.status_code == 204, deleted.text

    after = await client.get(f"{API}/adt/admissions/{admission_id}/procedures")
    assert after.status_code == 200
    assert after.json() == []

    missing_delete = await client.delete(
        f"{API}/adt/admissions/{admission_id}/procedures/{record['id']}"
    )
    assert missing_delete.status_code == 404
