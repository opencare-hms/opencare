# SPDX-License-Identifier: AGPL-3.0-or-later
"""Amministrazione e statistiche: struttura, ruoli, backup, ricoveri, diagnosi."""

from __future__ import annotations

from datetime import timedelta
from typing import Any
from uuid import uuid4

import httpx
from sqlalchemy import select

from opencare.core.ids import new_ulid
from opencare.core.timeutil import utcnow
from opencare.db.models import (
    Admission,
    Bed,
    BedAssignment,
    Diagnosis,
    Encounter,
    Room,
    User,
)
from tests.support import API


async def create_patient(client: httpx.AsyncClient) -> dict[str, Any]:
    response = await client.post(
        f"{API}/patients",
        json={
            "last_name": f"Stats {uuid4().hex[:6]}",
            "first_name": "Luca",
            "birth_date": "1965-02-18",
            "sex": "M",
            "birth_place": "Enna",
            "fiscal_code": None,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def seed_admission(app, patient_id: str, code: str) -> None:
    async with app.state.db.session() as session:
        admin_id = await session.scalar(select(User.id).where(User.username == "admin"))
        room = await session.scalar(select(Room).limit(1))
        bed = await session.scalar(select(Bed).where(Bed.room_id == room.id).limit(1))
        encounter = Encounter(
            id=new_ulid(),
            patient_id=patient_id,
            type="INPATIENT",
            started_at=utcnow() - timedelta(days=3),
            created_by=admin_id,
        )
        session.add(encounter)
        await session.flush()
        admission = Admission(
            id=new_ulid(),
            encounter_id=encounter.id,
            admission_type="ORDINARY",
            admission_source="DIRECT",
            admitted_at=utcnow() - timedelta(days=3),
            discharged_at=utcnow() - timedelta(days=1),
            discharge_outcome="HOME",
            los_days=2,
            created_by=admin_id,
        )
        session.add(admission)
        await session.flush()
        session.add(
            BedAssignment(
                id=new_ulid(),
                admission_id=admission.id,
                bed_id=bed.id,
                from_at=utcnow() - timedelta(days=3),
                assigned_by=admin_id,
            )
        )
        session.add(
            Diagnosis(
                id=new_ulid(),
                encounter_id=encounter.id,
                coding_system="ICD10",
                code=code,
                kind="PRIMARY",
                diagnosed_at=utcnow(),
                created_by=admin_id,
            )
        )
        bed.status = "OCCUPIED"
        await session.commit()


async def test_admin_configuration_and_stats(
    admin_client: httpx.AsyncClient, app
) -> None:
    department = await admin_client.post(
        f"{API}/admin/departments",
        json={"code": f"D{uuid4().hex[:4].upper()}", "name": "Day Hospital", "kind": "DAY"},
    )
    assert department.status_code == 201, department.text
    department_id = department.json()["id"]
    duplicate = await admin_client.post(
        f"{API}/admin/departments",
        json={"code": department.json()["code"], "name": "Duplicato"},
    )
    assert duplicate.status_code == 409

    room = await admin_client.post(
        f"{API}/admin/rooms",
        json={"department_id": department_id, "code": "R1", "name": "Sala 1", "capacity": 2},
    )
    assert room.status_code == 201, room.text
    bed = await admin_client.post(
        f"{API}/admin/beds",
        json={"room_id": room.json()["id"], "code": "L1"},
    )
    assert bed.status_code == 201, bed.text
    blocked = await admin_client.patch(
        f"{API}/admin/beds/{bed.json()['id']}",
        json={"status": "BLOCKED", "block_reason": "Manutenzione programmata"},
    )
    assert blocked.status_code == 200
    assert blocked.json()["status"] == "BLOCKED"

    parameter = await admin_client.patch(
        f"{API}/admin/parameters",
        json={"key": "stats.default_window_days", "value": 30, "value_type": "int"},
    )
    assert parameter.status_code == 200, parameter.text
    assert parameter.json()["value"] == 30
    organization = await admin_client.put(
        f"{API}/admin/organization", json={"legal_name": "Azienda Ospedaliera Demo"}
    )
    assert organization.status_code == 200
    assert organization.json()["legal_name"] == "Azienda Ospedaliera Demo"

    discharge_type = await admin_client.post(
        f"{API}/admin/discharge-types",
        json={"code": f"DT{uuid4().hex[:3].upper()}", "outcome": "HOME"},
    )
    assert discharge_type.status_code == 201, discharge_type.text

    role = await admin_client.post(
        f"{API}/admin/roles",
        json={"code": f"analista_{uuid4().hex[:4]}", "name_key": "role.analyst"},
    )
    assert role.status_code == 201, role.text
    updated = await admin_client.put(
        f"{API}/admin/roles/{role.json()['id']}/permissions",
        json={"permissions": ["stats.read", "patient.read"]},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["permissions"] == ["patient.read", "stats.read"]
    unknown = await admin_client.put(
        f"{API}/admin/roles/{role.json()['id']}/permissions",
        json={"permissions": ["non.esiste"]},
    )
    assert unknown.status_code == 422

    backup = await admin_client.post(f"{API}/admin/backup")
    assert backup.status_code == 201, backup.text
    assert backup.json()["sha256"]
    backups = await admin_client.get(f"{API}/admin/backups")
    assert backups.status_code == 200
    assert backups.json()[0]["id"] == backup.json()["id"]
    info = await admin_client.get(f"{API}/admin/system/info")
    assert info.status_code == 200, info.text
    assert info.json()["database_size"] > 0
    assert info.json()["backups"] >= 1

    patient = await create_patient(admin_client)
    await seed_admission(app, patient["id"], "I10")

    admissions = await admin_client.get(f"{API}/stats/admissions")
    assert admissions.status_code == 200, admissions.text
    assert admissions.json()["admissions"] == 1
    assert admissions.json()["discharges"] == 1
    assert admissions.json()["average_los_days"] == 2.0
    assert admissions.json()["occupancy"]

    diagnoses = await admin_client.get(f"{API}/stats/diagnoses")
    assert diagnoses.status_code == 200, diagnoses.text
    assert any(row["code"] == "I10" for row in diagnoses.json()["rows"])

    mortality = await admin_client.get(f"{API}/stats/mortality")
    assert mortality.status_code == 200
    assert mortality.json()["deaths"] == 0

    codes = await admin_client.get(f"{API}/admin/codes", params={"q": "I1"})
    assert codes.status_code == 200, codes.text
    assert codes.json()[0]["code"] == "I10"

    export = await admin_client.get(
        f"{API}/stats/export", params={"report": "admissions", "format": "csv"}
    )
    assert export.status_code == 200
    assert export.headers["content-type"].startswith("text/csv")
    assert "Reparto" in export.text
    unsupported = await admin_client.get(
        f"{API}/stats/export", params={"report": "admissions", "format": "xlsx"}
    )
    assert unsupported.status_code == 422
