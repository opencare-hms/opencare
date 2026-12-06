# SPDX-License-Identifier: AGPL-3.0-or-later
"""Integrazione HTTP di ADT: letti, ricoveri, trasferimenti, dimissioni, cartella."""

from __future__ import annotations

from typing import Any
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from tests.support import ADMIN_USERNAME, API, USER_PASSWORD, login, make_client

PATIENT = {
    "last_name": "Rizzo",
    "first_name": "Concetta",
    "birth_date": "1980-01-01",
    "sex": "F",
    "birth_place": "Siracusa",
    "fiscal_code": "RZZCCT80A41I754X",
}


async def create_patient(client: httpx.AsyncClient, **overrides: Any) -> dict[str, Any]:
    suffix = uuid4().hex[:6]
    payload = {
        **PATIENT,
        "last_name": f"Paziente {suffix}",
        "first_name": "Test",
        **overrides,
    }
    response = await client.post(f"{API}/patients", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


async def board(client: httpx.AsyncClient) -> dict[str, Any]:
    response = await client.get(f"{API}/adt/board")
    assert response.status_code == 200, response.text
    return {item["code"]: item for item in response.json()}


async def free_bed(client: httpx.AsyncClient, department: str) -> dict[str, Any]:
    codes = await board(client)
    department_id = codes[department]["id"]
    detail = await client.get(f"{API}/adt/departments/{department_id}/beds")
    assert detail.status_code == 200, detail.text
    for room in detail.json()["rooms"]:
        for bed in room["beds"]:
            if bed["occupancy"] is None and bed["status"] == "FREE":
                return {"department_id": department_id, "bed_id": bed["id"], "room_id": room["id"]}
    raise AssertionError(f"nessun letto libero in {department}")


async def admit(client: httpx.AsyncClient, department: str = "MED") -> dict[str, Any]:
    patient = await create_patient(client, fiscal_code=None)
    spot = await free_bed(client, department)
    response = await client.post(
        f"{API}/adt/admissions",
        json={
            "patient_id": patient["id"],
            "department_id": spot["department_id"],
            "admission_type": "ORDINARY",
            "bed_id": spot["bed_id"],
            "admitting_diagnosis": "Dispnea ingravescente",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def test_board_lists_seeded_rooms_and_beds(admin_client: httpx.AsyncClient) -> None:
    codes = await board(admin_client)
    assert {"PS", "MED", "CHIR"} <= set(codes)
    assert codes["MED"]["total_beds"] > 0
    assert codes["PS"]["rooms"][0]["code"] == "OBI"
    assert codes["MED"]["available_beds"] == codes["MED"]["total_beds"]


async def test_admission_assigns_bed_and_projects_patient_status(
    admin_client: httpx.AsyncClient,
) -> None:
    detail = await admit(admin_client)
    assert detail["state"] == "ACTIVE"
    assert detail["bed_code"]
    assert detail["sdo_status"] == "DRAFT"
    assert detail["admitted_at"]
    assert detail["responsible_doctor_id"]

    patient = await admin_client.get(f"{API}/patients/{detail['patient_id']}")
    assert patient.status_code == 200
    assert patient.json()["current_status"]["location_type"] == "ADMITTED"
    assert patient.json()["current_status"]["bed_id"] == detail["bed_id"]

    codes = await board(admin_client)
    department = next(item for item in codes.values() if item["id"] == detail["department_id"])
    occupied = [
        bed for room in department["rooms"] for bed in room["beds"] if bed["id"] == detail["bed_id"]
    ][0]
    assert occupied["occupancy"]["admission_id"] == detail["id"]

    audit = await admin_client.get(
        f"{API}/admin/audit-log", params={"action": "adt.admission_created"}
    )
    assert audit.status_code == 200
    assert audit.json()["items"][0]["entity_id"] == detail["id"]


async def test_admission_validation_and_bed_conflicts(
    admin_client: httpx.AsyncClient,
) -> None:
    first = await admit(admin_client)
    same_patient = await admin_client.post(
        f"{API}/adt/admissions",
        json={
            "patient_id": first["patient_id"],
            "department_id": first["department_id"],
            "admission_type": "ORDINARY",
        },
    )
    assert same_patient.status_code == 409
    assert same_patient.json()["error"]["code"] == "adt.patient_already_admitted"

    other = await create_patient(admin_client, fiscal_code=None, first_name="Lucia")
    taken = await admin_client.post(
        f"{API}/adt/admissions",
        json={
            "patient_id": other["id"],
            "department_id": first["department_id"],
            "admission_type": "ORDINARY",
            "bed_id": first["bed_id"],
        },
    )
    assert taken.status_code == 409
    assert taken.json()["error"]["code"] == "adt.bed_occupied"

    from_er = await admin_client.post(
        f"{API}/adt/admissions",
        json={
            "patient_id": other["id"],
            "department_id": first["department_id"],
            "admission_type": "FROM_ER",
        },
    )
    assert from_er.status_code == 422
    assert from_er.json()["error"]["code"] == "adt.er_access_required"


async def test_clinical_records_notes_observations_and_immutability(
    admin_client: httpx.AsyncClient, app
) -> None:
    detail = await admit(admin_client)
    admission_id = detail["id"]

    note = await admin_client.post(
        f"{API}/adt/admissions/{admission_id}/notes",
        json={"note_type": "ADMISSION", "body": "Paziente vigile, dispnoico a riposo."},
    )
    assert note.status_code == 201, note.text
    note_id = note.json()["id"]

    correction = await admin_client.post(
        f"{API}/adt/admissions/{admission_id}/notes",
        json={
            "note_type": "PROGRESS",
            "body": "Rettifica: dispnea solo da sforzo.",
            "corrects_note_id": note_id,
        },
    )
    assert correction.status_code == 201
    assert correction.json()["corrects_note_id"] == note_id

    notes = await admin_client.get(f"{API}/adt/admissions/{admission_id}/notes")
    assert notes.status_code == 200
    assert len(notes.json()) == 2

    observation = await admin_client.post(
        f"{API}/adt/admissions/{admission_id}/observations",
        json={
            "values": {
                "respiratory_rate": 26,
                "spo2": 90,
                "systolic_bp": 88,
                "pulse": 104,
                "temperature": 38.4,
                "on_oxygen": True,
            }
        },
    )
    assert observation.status_code == 201, observation.text
    body = observation.json()
    assert body["news2_score"] == 13
    assert body["is_abnormal"] is True
    assert body["values"]["spo2"] == 90

    invalid = await admin_client.post(
        f"{API}/adt/admissions/{admission_id}/observations",
        json={"values": {"spo2": 200}},
    )
    assert invalid.status_code == 422

    diagnosis = await admin_client.post(
        f"{API}/adt/admissions/{admission_id}/diagnoses",
        json={"code": "J44.1", "description": "BPCO riacutizzata", "kind": "PRIMARY"},
    )
    assert diagnosis.status_code == 201, diagnosis.text
    assert diagnosis.json()["coding_system"] == "ICD10"

    handover = await admin_client.post(
        f"{API}/adt/admissions/{admission_id}/handovers",
        json={"shift": "NIGHT", "body": "Parametri stabili, ossigeno a 2 l/min."},
    )
    assert handover.status_code == 201, handover.text

    async with app.state.db.session() as session:
        with pytest.raises(IntegrityError):
            await session.execute(
                text("UPDATE clinical_notes SET body_enc = 'x' WHERE id = :id"),
                {"id": note_id},
            )
            await session.commit()


async def test_transfer_moves_bed_and_department(admin_client: httpx.AsyncClient) -> None:
    detail = await admit(admin_client)
    target = await free_bed(admin_client, "CHIR")
    response = await admin_client.post(
        f"{API}/adt/admissions/{detail['id']}/transfer",
        json={
            "to_department_id": target["department_id"],
            "to_bed_id": target["bed_id"],
            "reason": "Esigenza chirurgica urgente",
        },
    )
    assert response.status_code == 200, response.text
    transferred = response.json()
    assert transferred["department_id"] == target["department_id"]
    assert transferred["bed_id"] == target["bed_id"]
    assert len(transferred["transfers"]) == 1

    old = await admin_client.get(f"{API}/adt/beds/{detail['bed_id']}/history")
    assert old.status_code == 200
    assert old.json()[0]["to_at"] is not None
    assert old.json()[0]["admission_id"] == detail["id"]


async def test_discharge_requires_diagnosis_and_frees_bed(
    admin_client: httpx.AsyncClient,
) -> None:
    detail = await admit(admin_client)
    missing = await admin_client.post(
        f"{API}/adt/admissions/{detail['id']}/discharge",
        json={"discharge_outcome": "HOME"},
    )
    assert missing.status_code == 422
    assert missing.json()["error"]["code"] == "adt.discharge_diagnosis_required"

    history = await admin_client.get(f"{API}/adt/beds/{detail['bed_id']}/history")
    assignments = history.json()

    response = await admin_client.post(
        f"{API}/adt/admissions/{detail['id']}/discharge",
        json={
            "discharge_outcome": "HOME",
            "icd10_discharge": "J44.1",
            "discharge_diagnosis": "BPCO riacutizzata, compensata",
        },
    )
    assert response.status_code == 200, response.text
    discharged = response.json()
    assert discharged["state"] == "DISCHARGED"
    assert discharged["los_days"] == 0
    assert discharged["bed_id"] is None
    assert discharged["sdo_status"] == "DRAFT"

    codes = await board(admin_client)
    department = next(item for item in codes.values() if item["id"] == detail["department_id"])
    bed = [
        bed for room in department["rooms"] for bed in room["beds"] if bed["id"] == detail["bed_id"]
    ][0]
    assert bed["status"] == "FREE"
    assert bed["occupancy"] is None

    note = await admin_client.post(
        f"{API}/adt/admissions/{detail['id']}/notes",
        json={"body": "Nota dopo la chiusura"},
    )
    assert note.status_code == 409
    assert note.json()["error"]["code"] == "adt.encounter_closed"

    again = await admin_client.post(
        f"{API}/adt/admissions/{detail['id']}/discharge",
        json={"discharge_outcome": "HOME", "icd10_discharge": "J44.1"},
    )
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "adt.admission_already_discharged"

    cancelled = await admin_client.post(
        f"{API}/adt/admissions/{detail['id']}/discharge/cancel",
        json={"reason": "Dimissione registrata sul paziente errato"},
    )
    assert cancelled.status_code == 200, cancelled.text
    reopened = cancelled.json()
    assert reopened["state"] == "ACTIVE"
    assert reopened["bed_id"] == detail["bed_id"]
    assert reopened["discharge_cancelled_at"]

    assert assignments  # la cronologia resta consultabile


async def test_death_discharge_sets_patient_deceased(admin_client: httpx.AsyncClient) -> None:
    detail = await admit(admin_client)
    response = await admin_client.post(
        f"{API}/adt/admissions/{detail['id']}/discharge",
        json={"discharge_outcome": "DECEASED", "notes": "Exitus alle 04:20"},
    )
    assert response.status_code == 200, response.text
    assert response.json()["state"] == "DECEASED"
    assert response.json()["sdo_status"] == "EXCLUDED"

    patient = await admin_client.get(f"{API}/patients/{detail['patient_id']}")
    assert patient.json()["status"] == "DECEASED"
    assert patient.json()["current_status"]["location_type"] == "DECEASED"


async def test_bed_block_and_unblock(admin_client: httpx.AsyncClient) -> None:
    spot = await free_bed(admin_client, "ORT")
    short = await admin_client.post(f"{API}/adt/beds/{spot['bed_id']}/block", json={"reason": "x"})
    assert short.status_code == 400

    blocked = await admin_client.post(
        f"{API}/adt/beds/{spot['bed_id']}/block",
        json={"reason": "Manutenzione impianto ossigeno"},
    )
    assert blocked.status_code == 200, blocked.text
    assert blocked.json()["status"] == "BLOCKED"

    patient = await create_patient(admin_client, fiscal_code=None, last_name="Bloccato")
    refused = await admin_client.post(
        f"{API}/adt/admissions",
        json={
            "patient_id": patient["id"],
            "department_id": spot["department_id"],
            "admission_type": "ORDINARY",
            "bed_id": spot["bed_id"],
        },
    )
    assert refused.status_code == 409
    assert refused.json()["error"]["code"] == "adt.bed_blocked"

    released = await admin_client.delete(f"{API}/adt/beds/{spot['bed_id']}/block")
    assert released.status_code == 200
    assert released.json()["status"] == "FREE"


async def test_permissions_are_enforced(app, user_factory) -> None:
    await user_factory("auditor.adt", ["readonly_auditor"])
    async with make_client(app) as user_client:
        response = await login(user_client, username="auditor.adt", password=USER_PASSWORD)
        assert response.status_code == 200, response.text

        assert (await user_client.get(f"{API}/adt/board")).status_code == 403
        assert (await user_client.get(f"{API}/adt/admissions")).status_code == 403


async def test_intervention_resolves_surgeon_username(admin_client: httpx.AsyncClient) -> None:
    detail = await admit(admin_client)
    created = await admin_client.post(
        f"{API}/adt/admissions/{detail['id']}/interventions",
        json={
            "name": "Appendicectomia laparoscopica",
            "code": "4700",
            "surgeon_id": ADMIN_USERNAME,
            "outcome": "COMPLETED",
        },
    )
    assert created.status_code == 201, created.text
    # Lo username viene risolto nell'id utente usato dalla chiave esterna.
    assert created.json()["surgeon_id"] != ADMIN_USERNAME

    unknown = await admin_client.post(
        f"{API}/adt/admissions/{detail['id']}/interventions",
        json={"name": "Colecistectomia", "surgeon_id": "chirurgo.inesistente"},
    )
    assert unknown.status_code == 422, unknown.text
    assert unknown.json()["error"]["code"] == "adt.surgeon_not_found"
