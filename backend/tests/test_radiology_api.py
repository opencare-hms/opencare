# SPDX-License-Identifier: AGPL-3.0-or-later
"""Radiologia: catalogo, ciclo richiesta→studio→referto, critici e permessi."""

from __future__ import annotations

from typing import Any
from uuid import uuid4

import httpx

from tests.support import API, USER_PASSWORD, login, make_client


async def create_patient(client: httpx.AsyncClient) -> dict[str, Any]:
    response = await client.post(
        f"{API}/patients",
        json={
            "last_name": f"Rad {uuid4().hex[:6]}",
            "first_name": "Elena",
            "birth_date": "1965-04-11",
            "sex": "F",
            "birth_place": "Noto",
            "fiscal_code": None,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def create_exam(client: httpx.AsyncClient) -> str:
    code = f"TST-{uuid4().hex[:6].upper()}"
    response = await client.post(
        f"{API}/radiology/exams",
        json={
            "code": code,
            "name": "TC addome di prova",
            "modality": "CT",
            "body_part": "Addome",
            "contrast_required": True,
            "duration_minutes": 25,
            "preparation": "Digiuno da 6 ore.",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


async def create_request(
    client: httpx.AsyncClient, patient_id: str, exam_id: str
) -> dict[str, Any]:
    response = await client.post(
        f"{API}/radiology/requests",
        json={
            "patient_id": patient_id,
            "exam_id": exam_id,
            "priority": "STAT",
            "clinical_question": "Dolore addominale acuto in PS.",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def test_full_radiology_workflow(admin_client: httpx.AsyncClient) -> None:
    exam_id = await create_exam(admin_client)
    patient = await create_patient(admin_client)
    request = await create_request(admin_client, patient["id"], exam_id)
    assert request["status"] == "REQUESTED"
    assert request["priority"] == "STAT"
    assert request["origin"] == "OUTPATIENT"

    # Non si può completare un esame mai iniziato.
    premature = await admin_client.post(
        f"{API}/radiology/requests/{request['id']}/complete", json={}
    )
    assert premature.status_code == 409, premature.text

    scheduled = await admin_client.post(
        f"{API}/radiology/requests/{request['id']}/schedule",
        json={"scheduled_at": "2030-01-02T09:30:00"},
    )
    assert scheduled.status_code == 200, scheduled.text
    assert scheduled.json()["status"] == "SCHEDULED"

    arrived = await admin_client.post(
        f"{API}/radiology/requests/{request['id']}/arrive", json={}
    )
    assert arrived.status_code == 200, arrived.text

    started = await admin_client.post(
        f"{API}/radiology/requests/{request['id']}/start",
        json={"equipment": "Somatom go.Up"},
    )
    assert started.status_code == 200, started.text
    accession = started.json()["accession_number"]
    assert accession.startswith("ACC-")

    completed = await admin_client.post(
        f"{API}/radiology/requests/{request['id']}/complete",
        json={
            "images_count": 412,
            "dose_dlp": 320.5,
            "contrast_used": True,
            "contrast_agent": "Iodio 350 mg/mL",
        },
    )
    assert completed.status_code == 200, completed.text
    study_id = completed.json()["study_id"]

    draft = await admin_client.post(
        f"{API}/radiology/studies/{study_id}/report",
        json={
            "technique": "TC addome con mdc, strato sottile.",
            "findings": "Fegato nei limiti. Colecisti distesa con calcolo.",
            "impression": "Colelitiasi senza segni di colecistite acuta.",
            "recommendation": "Correlare con clinica; ecografia di controllo.",
            "critical_finding": False,
        },
    )
    assert draft.status_code == 200, draft.text
    assert draft.json()["status"] == "DRAFT"

    # Una bozza non è ancora un referto: la richiesta resta COMPLETED.
    detail = await admin_client.get(f"{API}/radiology/requests/{request['id']}")
    assert detail.status_code == 200, detail.text
    assert detail.json()["request"]["status"] == "COMPLETED"
    assert detail.json()["report"]["status"] == "DRAFT"

    signed = await admin_client.post(f"{API}/radiology/studies/{study_id}/sign")
    assert signed.status_code == 200, signed.text
    assert signed.json()["status"] == "FINAL"
    assert signed.json()["signed_at"] is not None

    after = await admin_client.get(f"{API}/radiology/requests/{request['id']}")
    assert after.json()["request"]["status"] == "REPORTED"
    assert after.json()["request"]["report_status"] == "FINAL"

    # Un referto firmato non si riscrive: si integra con un addendum.
    locked = await admin_client.post(
        f"{API}/radiology/studies/{study_id}/report",
        json={"findings": "Nuovo testo", "impression": "Nuova conclusione"},
    )
    assert locked.status_code == 409, locked.text

    addendum = await admin_client.post(
        f"{API}/radiology/studies/{study_id}/addendum",
        json={"addendum": "Controllo ecografico eseguito: colelitiasi confermata."},
    )
    assert addendum.status_code == 200, addendum.text
    assert "Controllo ecografico" in addendum.json()["addendum"]

    history = await admin_client.get(f"{API}/radiology/patients/{patient['id']}")
    assert history.status_code == 200, history.text
    assert [row["id"] for row in history.json()] == [request["id"]]

    worklist = await admin_client.get(f"{API}/radiology/worklist")
    assert worklist.status_code == 200, worklist.text
    assert all(row["status"] not in {"REPORTED"} for row in worklist.json()["rows"])

    stats = await admin_client.get(
        f"{API}/radiology/stats?from=2020-01-01T00:00:00&to=2100-01-01T00:00:00"
    )
    assert stats.status_code == 200, stats.text
    body = stats.json()
    assert body["requested"] >= 1
    assert body["reported"] >= 1
    assert body["completed"] >= 1


async def test_critical_finding_must_be_communicated(
    admin_client: httpx.AsyncClient,
) -> None:
    exam_id = await create_exam(admin_client)
    patient = await create_patient(admin_client)
    request = await create_request(admin_client, patient["id"], exam_id)
    await admin_client.post(
        f"{API}/radiology/requests/{request['id']}/arrive", json={}
    )
    started = await admin_client.post(
        f"{API}/radiology/requests/{request['id']}/start", json={}
    )
    study_id = started.json()["study_id"]
    await admin_client.post(
        f"{API}/radiology/requests/{request['id']}/complete", json={"images_count": 3}
    )
    await admin_client.post(
        f"{API}/radiology/studies/{study_id}/report",
        json={
            "findings": "Pneumoperitoneo in sede sottodiaframmatica.",
            "impression": "Pneumoperitoneo: urgenza chirurgica.",
            "critical_finding": True,
        },
    )
    await admin_client.post(f"{API}/radiology/studies/{study_id}/sign")

    stats = await admin_client.get(
        f"{API}/radiology/stats?from=2020-01-01T00:00:00&to=2100-01-01T00:00:00"
    )
    assert stats.json()["critical_pending"] >= 1

    notified = await admin_client.post(
        f"{API}/radiology/studies/{study_id}/critical-notify",
        json={"notified_to": "Dott. Chirurgia di guardia"},
    )
    assert notified.status_code == 200, notified.text
    assert notified.json()["critical_notified_at"] is not None

    again = await admin_client.get(
        f"{API}/radiology/stats?from=2020-01-01T00:00:00&to=2100-01-01T00:00:00"
    )
    assert again.json()["critical_pending"] == 0


async def test_cancel_requires_reason_and_state(
    admin_client: httpx.AsyncClient,
) -> None:
    exam_id = await create_exam(admin_client)
    patient = await create_patient(admin_client)
    request = await create_request(admin_client, patient["id"], exam_id)

    short = await admin_client.post(
        f"{API}/radiology/requests/{request['id']}/cancel", json={"reason": "no"}
    )
    assert short.status_code == 400, short.text

    cancelled = await admin_client.post(
        f"{API}/radiology/requests/{request['id']}/cancel",
        json={"reason": "Paziente non presentato, esame riprogrammato."},
    )
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["status"] == "CANCELLED"

    # Dopo l'annullamento nessuna transizione è più ammessa.
    again = await admin_client.post(
        f"{API}/radiology/requests/{request['id']}/arrive", json={}
    )
    assert again.status_code == 409, again.text


async def test_permissions_split_request_work_report(
    admin_client: httpx.AsyncClient, app, user_factory
) -> None:
    exam_id = await create_exam(admin_client)
    patient = await create_patient(admin_client)

    request = await create_request(admin_client, patient["id"], exam_id)
    await admin_client.post(f"{API}/radiology/requests/{request['id']}/arrive", json={})
    started = await admin_client.post(
        f"{API}/radiology/requests/{request['id']}/start", json={}
    )
    study_id = started.json()["study_id"]
    await admin_client.post(
        f"{API}/radiology/requests/{request['id']}/complete", json={"images_count": 2}
    )

    await user_factory("rad.tecnico", ["lab_technician"])
    await user_factory("rad.radiologo", ["radiologist"])

    technician = make_client(app)
    logged = await login(technician, username="rad.tecnico", password=USER_PASSWORD)
    assert logged.status_code == 200, logged.text
    radiologist = make_client(app)
    logged = await login(radiologist, username="rad.radiologo", password=USER_PASSWORD)
    assert logged.status_code == 200, logged.text

    # Il tecnico esegue ma non referta.
    denied = await technician.post(
        f"{API}/radiology/studies/{study_id}/report",
        json={"findings": "Testo", "impression": "Conclusione"},
    )
    assert denied.status_code == 403, denied.text

    # Il radiologo referta ma non crea richieste.
    denied_request = await radiologist.post(
        f"{API}/radiology/requests",
        json={"patient_id": patient["id"], "exam_id": exam_id},
    )
    assert denied_request.status_code == 403, denied_request.text

    allowed = await radiologist.post(
        f"{API}/radiology/studies/{study_id}/report",
        json={
            "findings": "Addome nei limiti.",
            "impression": "Nella norma.",
            "critical_finding": False,
        },
    )
    assert allowed.status_code == 200, allowed.text

    await technician.aclose()
    await radiologist.aclose()
