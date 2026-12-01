# SPDX-License-Identifier: AGPL-3.0-or-later
"""Materno-infantile e vaccinazioni: flusso completo e certificato PDF."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any
from uuid import uuid4

import httpx

from tests.support import API


async def create_patient(client: httpx.AsyncClient, sex: str = "F") -> dict[str, Any]:
    response = await client.post(
        f"{API}/patients",
        json={
            "last_name": f"Maternal {uuid4().hex[:6]}",
            "first_name": "Giulia",
            "birth_date": "1990-05-10",
            "sex": sex,
            "birth_place": "Catania",
            "fiscal_code": None,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def test_pregnancy_delivery_and_vaccinations(admin_client: httpx.AsyncClient) -> None:
    mother = await create_patient(admin_client)
    pregnancy = await admin_client.post(
        f"{API}/maternal/pregnancies",
        json={
            "patient_id": mother["id"],
            "lmp": (date.today() - timedelta(days=140)).isoformat(),
            "gravida": 2,
            "para": 1,
            "risk_level": "MEDIUM",
        },
    )
    assert pregnancy.status_code == 201, pregnancy.text
    body = pregnancy.json()
    pregnancy_id = body["pregnancy"]["id"]
    assert body["pregnancy"]["edd"] is not None
    assert body["pregnancy"]["status"] == "ACTIVE"

    duplicate = await admin_client.post(
        f"{API}/maternal/pregnancies", json={"patient_id": mother["id"], "edd": "2027-01-01"}
    )
    assert duplicate.status_code == 409

    visit = await admin_client.post(
        f"{API}/maternal/pregnancies/{pregnancy_id}/visits",
        json={
            "weight_kg": 68.4,
            "pa_systolic": 118,
            "pa_diastolic": 76,
            "findings": "Controllo regolare, presenti movimenti fetali.",
            "risk_level": "LOW",
        },
    )
    assert visit.status_code == 201, visit.text
    assert visit.json()["visits"][0]["gestational_week"] == 20
    assert visit.json()["pregnancy"]["risk_level"] == "LOW"

    delivery = await admin_client.post(
        f"{API}/maternal/pregnancies/{pregnancy_id}/delivery",
        json={
            "mode": "VAGINAL",
            "newborns": [
                {
                    "first_name": "Anna",
                    "sex": "F",
                    "apgar_1": 9,
                    "apgar_5": 10,
                    "weight_g": 3200,
                    "length_cm": 50,
                }
            ],
        },
    )
    assert delivery.status_code == 201, delivery.text
    detail = delivery.json()
    assert detail["delivery"]["mode"] == "VAGINAL"
    assert len(detail["newborns"]) == 1
    assert detail["newborns"][0]["chart_number"]
    assert detail["newborns"][0]["last_name"] == mother["last_name"]
    newborn_patient_id = detail["newborns"][0]["patient_id"]

    pregnancy_after = await admin_client.get(f"{API}/maternal/pregnancies/{pregnancy_id}")
    assert pregnancy_after.json()["pregnancy"]["status"] == "DELIVERED"
    assert pregnancy_after.json()["delivery"]["id"] == detail["delivery"]["id"]

    vaccine = await admin_client.post(
        f"{API}/vaccines",
        json={
            "code": f"FLU{uuid4().hex[:3].upper()}",
            "name_key": "vaccine.influenza",
            "doses_required": 2,
            "interval_days": 30,
        },
    )
    assert vaccine.status_code == 201, vaccine.text
    first_dose = await admin_client.post(
        f"{API}/vaccinations",
        json={
            "patient_id": newborn_patient_id,
            "vaccine_id": vaccine.json()["id"],
            "dose_number": 1,
            "administered_on": (date.today() - timedelta(days=40)).isoformat(),
            "lot_number": "VAC-01",
            "site": "Coscia sinistra",
        },
    )
    assert first_dose.status_code == 201, first_dose.text
    assert first_dose.json()["vaccine_code"] == vaccine.json()["code"]

    repeated = await admin_client.post(
        f"{API}/vaccinations",
        json={
            "patient_id": newborn_patient_id,
            "vaccine_id": vaccine.json()["id"],
            "dose_number": 1,
            "administered_on": date.today().isoformat(),
        },
    )
    assert repeated.status_code == 409

    due = await admin_client.get(
        f"{API}/vaccinations/due",
        params={"patient_id": newborn_patient_id, "within_days": 30},
    )
    assert due.status_code == 200, due.text
    assert due.json()[0]["next_dose"] == 2
    assert due.json()[0]["overdue"] is True

    flow = await admin_client.post(
        f"{API}/flows/VACCINAZIONI/build",
        json={
            "period_start": (date.today() - timedelta(days=365)).isoformat(),
            "period_end": date.today().isoformat(),
            "format": "CSV",
        },
    )
    assert flow.status_code == 201, flow.text
    assert flow.json()["items"][0]["payload"]["vaccino"] == vaccine.json()["code"]

    certificate = await admin_client.get(
        f"{API}/vaccinations/certificate/{newborn_patient_id}"
    )
    assert certificate.status_code == 200, certificate.text
    assert certificate.content.startswith(b"%PDF-1.4")
    assert certificate.headers["x-certificate-id"]

    other = await create_patient(admin_client)
    assert other["id"] != newborn_patient_id
