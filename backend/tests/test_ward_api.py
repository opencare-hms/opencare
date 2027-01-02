# SPDX-License-Identifier: AGPL-3.0-or-later
"""Test API degenza: consulenze, SUT, bilancio idrico, score, qualità, social, blocco operatorio."""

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
            "last_name": f"Reparto {uuid4().hex[:6]}",
            "first_name": "Luca",
            "birth_date": "1960-03-12",
            "sex": "M",
            "birth_place": "Torino",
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
            "admitting_diagnosis": "Polmonite",
        },
    )
    assert admission.status_code == 201, admission.text
    return admission.json()


async def test_consultation_therapy_fluid_and_score(admin_client: httpx.AsyncClient) -> None:
    client = admin_client
    admission = await create_admission(client)
    admission_id = admission["id"]

    # Consulenze
    requested = await client.post(
        f"{API}/adt/admissions/{admission_id}/consultations",
        json={"specialty": "Cardiologia", "reason": "Valutazione preoperatoria"},
    )
    assert requested.status_code == 201, requested.text
    consultation = requested.json()
    assert consultation["status"] == "REQUESTED"
    responded = await client.post(
        f"{API}/adt/admissions/{admission_id}/consultations/{consultation['id']}/respond",
        json={"response": "Nessuna controindicazione cardiologica."},
    )
    assert responded.status_code == 200, responded.text
    assert responded.json()["status"] == "DONE"
    listed = await client.get(f"{API}/adt/admissions/{admission_id}/consultations")
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    # Scheda Unica di Terapia: orari, prescrizione, piano del giorno, somministrazione
    times = await client.get(f"{API}/adt/therapy/times")
    assert times.status_code == 200, times.text
    assert "08:00" in times.json()["times"]
    updated_times = await client.put(
        f"{API}/adt/therapy/times", json={"times": ["08:00", "20:00"]}
    )
    assert updated_times.status_code == 200, updated_times.text
    assert updated_times.json()["times"] == ["08:00", "20:00"]

    prescription = await client.post(
        f"{API}/adt/admissions/{admission_id}/therapy",
        json={
            "drug_name": "Paracetamolo",
            "dose": "1000 mg",
            "route": "OS",
            "frequency": "due volte al giorno",
        },
    )
    assert prescription.status_code == 201, prescription.text
    body = prescription.json()
    assert body["schedule_times"] == ["08:00", "20:00"]

    schedule = await client.get(
        f"{API}/adt/admissions/{admission_id}/therapy/schedule?day={date.today().isoformat()}"
    )
    assert schedule.status_code == 200, schedule.text
    slots = schedule.json()
    assert len(slots) == 2
    assert all(slot["status"] == "PENDING" for slot in slots)
    admin_result = await client.post(
        f"{API}/adt/admissions/{admission_id}/therapy/{body['id']}/administrations",
        json={"scheduled_for": slots[0]["scheduled_for"], "status": "GIVEN"},
    )
    assert admin_result.status_code == 201, admin_result.text
    schedule_after = await client.get(
        f"{API}/adt/admissions/{admission_id}/therapy/schedule?day={date.today().isoformat()}"
    )
    statuses = [slot["status"] for slot in schedule_after.json()]
    assert "GIVEN" in statuses and "PENDING" in statuses
    stopped = await client.post(
        f"{API}/adt/admissions/{admission_id}/therapy/{body['id']}/stop"
    )
    assert stopped.status_code == 200, stopped.text
    assert stopped.json()["active"] is False

    # Bilancio idrico
    fluid = await client.post(
        f"{API}/adt/admissions/{admission_id}/fluid-balance",
        json={"intake_oral_ml": 800, "intake_iv_ml": 500, "output_urine_ml": 900},
    )
    assert fluid.status_code == 201, fluid.text
    fluid_page = await client.get(f"{API}/adt/admissions/{admission_id}/fluid-balance")
    assert fluid_page.status_code == 200, fluid_page.text
    assert fluid_page.json()["totals"] == {
        "intake_ml": 1300,
        "output_ml": 900,
        "balance_ml": 400,
    }
    assert len(fluid_page.json()["daily"]) == 1

    # Score SOFA con calcolo automatico
    score = await client.post(
        f"{API}/adt/admissions/{admission_id}/scores",
        json={
            "kind": "SOFA",
            "inputs": {
                "pao2_fio2": 250,
                "platelets": 120,
                "bilirubin": 1.5,
                "map": 80,
                "gcs": 15,
                "creatinine": 1.0,
            },
        },
    )
    assert score.status_code == 201, score.text
    score_body = score.json()
    assert score_body["total"] == 4
    assert score_body["components"]["respiration"] == 2
    scores = await client.get(f"{API}/adt/admissions/{admission_id}/scores")
    assert scores.status_code == 200
    assert len(scores.json()) == 1

    # Qualità e acquisizione dati per dimissione
    quality = await client.get(f"{API}/adt/admissions/{admission_id}/quality")
    assert quality.status_code == 200, quality.text
    checks = {item["code"]: item for item in quality.json()["checks"]}
    assert checks["diagnosis"]["ok"] is False
    assert checks["sdo_outcome"]["ok"] is False
    await client.post(
        f"{API}/adt/admissions/{admission_id}/diagnoses",
        json={"code": "J18.9", "description": "Polmonite non specificata", "kind": "PRIMARY"},
    )
    quality_after = await client.get(f"{API}/adt/admissions/{admission_id}/quality")
    assert quality_after.status_code == 200
    checks_after = {item["code"]: item for item in quality_after.json()["checks"]}
    assert checks_after["diagnosis"]["ok"] is True
    suggestions = await client.get(
        f"{API}/adt/admissions/{admission_id}/discharge-suggestions"
    )
    assert suggestions.status_code == 200, suggestions.text
    assert suggestions.json()["icd10_discharge"] == "J18.9"


async def test_qr_social_dashboard_icu_and_performance(admin_client: httpx.AsyncClient) -> None:
    client = admin_client
    admission = await create_admission(client)
    patient_id = admission["patient_id"]

    qr = await client.get(f"{API}/patients/{patient_id}/qr")
    assert qr.status_code == 200, qr.text
    qr_body = qr.json()
    assert qr_body["svg"].startswith("<svg")
    assert admission["chart_number"] in qr_body["payload"]

    # Chat e bacheca
    sent = await client.post(f"{API}/collab/chat", json={"body": "Buongiorno a tutti"})
    assert sent.status_code == 201, sent.text
    chat = await client.get(f"{API}/collab/chat")
    assert chat.status_code == 200
    assert any(row["body"] == "Buongiorno a tutti" for row in chat.json())
    post = await client.post(
        f"{API}/collab/bulletin", json={"title": "Riunione", "body": "Riunione alle 15"}
    )
    assert post.status_code == 201, post.text
    posts = await client.get(f"{API}/collab/bulletin")
    assert posts.status_code == 200
    assert posts.json()[0]["title"] == "Riunione"

    # Preferenze dashboard
    default_prefs = await client.get(f"{API}/me/dashboard")
    assert default_prefs.status_code == 200
    saved = await client.put(f"{API}/me/dashboard", json={"widgets": ["stats", "bulletin"]})
    assert saved.status_code == 200, saved.text
    assert saved.json()["widgets"] == ["stats", "bulletin"]

    # Board terapia intensiva e indicatori di performance
    icu = await client.get(f"{API}/icu/board")
    assert icu.status_code == 200, icu.text
    assert isinstance(icu.json(), list)
    performance = await client.get(f"{API}/stats/performance")
    assert performance.status_code == 200, performance.text
    payload = performance.json()
    assert "occupancy_rate_now" in payload
    assert "readmission_rate" in payload


async def test_surgery_extensions(admin_client: httpx.AsyncClient) -> None:
    client = admin_client
    admission = await create_admission(client)
    session = await client.post(f"{API}/surgery/sessions", json={})
    assert session.status_code == 201, session.text
    session_id = session.json()["id"]
    procedure = await client.post(
        f"{API}/surgery/sessions/{session_id}/procedures",
        json={
            "patient_id": admission["patient_id"],
            "admission_id": admission["id"],
            "procedure_name": "Appendicectomia",
        },
    )
    assert procedure.status_code == 201, procedure.text
    procedure_id = procedure.json()["id"]

    observation = await client.post(
        f"{API}/surgery/procedures/{procedure_id}/observations",
        json={"values": {"systolic_bp": 120, "pulse": 80, "spo2": 98}},
    )
    assert observation.status_code == 201, observation.text
    assert observation.json()["news2_score"] == 0

    medication = await client.post(
        f"{API}/surgery/procedures/{procedure_id}/medications",
        json={"drug_name": "Propofol", "dose": "2 mg/kg", "route": "EV"},
    )
    assert medication.status_code == 201, medication.text

    fluid = await client.post(
        f"{API}/surgery/procedures/{procedure_id}/fluids",
        json={"intake_ml": 1000, "output_ml": 300},
    )
    assert fluid.status_code == 201, fluid.text
    fluids = await client.get(f"{API}/surgery/procedures/{procedure_id}/fluids")
    assert fluids.status_code == 200
    assert fluids.json()["totals"]["balance_ml"] == 700

    count = await client.post(
        f"{API}/surgery/procedures/{procedure_id}/item-counts",
        json={"kind": "SPONGE", "item_name": "Garze", "initial_count": 10, "final_count": 10},
    )
    assert count.status_code == 201, count.text
    assert count.json()["correct"] is True

    record = await client.put(
        f"{API}/surgery/procedures/{procedure_id}/record",
        json={
            "airway": "IOT",
            "premedication": "Midazolam",
            "findings": "Appendice infiammata",
            "closure": "Punti staccati",
        },
    )
    assert record.status_code == 200, record.text
    assert record.json()["airway"] == "IOT"
    assert record.json()["findings"] == "Appendice infiammata"
