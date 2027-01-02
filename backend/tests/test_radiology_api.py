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


async def test_templates_claim_previous_reports_and_mirror_guard(
    admin_client: httpx.AsyncClient, app, user_factory
) -> None:
    exam_id = await create_exam(admin_client)
    patient = await create_patient(admin_client)

    # Primo esame completo e firmato: serve come referto precedente.
    first = await create_request(admin_client, patient["id"], exam_id)
    await admin_client.post(f"{API}/radiology/requests/{first['id']}/arrive", json={})
    started_first = await admin_client.post(
        f"{API}/radiology/requests/{first['id']}/start", json={}
    )
    await admin_client.post(
        f"{API}/radiology/requests/{first['id']}/complete", json={"images_count": 5}
    )
    await admin_client.post(
        f"{API}/radiology/studies/{started_first.json()['study_id']}/report",
        json={
            "findings": "Reperti del primo esame.",
            "impression": "Conclusione del primo esame.",
        },
    )
    signed = await admin_client.post(
        f"{API}/radiology/studies/{started_first.json()['study_id']}/sign"
    )
    assert signed.status_code == 200, signed.text

    # Secondo esame eseguito, in attesa di referto.
    second = await create_request(admin_client, patient["id"], exam_id)
    await admin_client.post(f"{API}/radiology/requests/{second['id']}/arrive", json={})
    started = await admin_client.post(
        f"{API}/radiology/requests/{second['id']}/start", json={}
    )
    assert started.status_code == 200, started.text
    study_id = started.json()["study_id"]
    await admin_client.post(
        f"{API}/radiology/requests/{second['id']}/complete", json={"images_count": 4}
    )

    await user_factory("rad.uno", ["radiologist"])
    await user_factory("rad.due", ["radiologist"])
    uno = make_client(app)
    due = make_client(app)
    assert (await login(uno, username="rad.uno", password=USER_PASSWORD)).status_code == 200
    assert (await login(due, username="rad.due", password=USER_PASSWORD)).status_code == 200

    # Gli elenchi di riferimento sono leggibili anche dal radiologo.
    ref = await uno.get(f"{API}/reference/departments")
    assert ref.status_code == 200, ref.text
    assert (await uno.get(f"{API}/reference/drugs")).status_code == 200

    # Modelli di referto: crea, elenca, modifica, elimina.
    created = await uno.post(
        f"{API}/radiology/report-templates",
        json={
            "name": "Modello TC di prova",
            "modality": "CT",
            "exam_id": exam_id,
            "technique": "TC con contrasto.",
            "findings": "Reperti tipici.",
            "impression": "Conclusione tipica.",
            "recommendation": "Controllo a 6 mesi.",
        },
    )
    assert created.status_code == 201, created.text
    template_id = created.json()["id"]
    listed = await uno.get(f"{API}/radiology/report-templates", params={"modality": "CT"})
    assert listed.status_code == 200, listed.text
    assert any(row["id"] == template_id for row in listed.json())
    patched = await uno.patch(
        f"{API}/radiology/report-templates/{template_id}",
        json={"impression": "Conclusione aggiornata."},
    )
    assert patched.status_code == 200, patched.text
    assert patched.json()["impression"] == "Conclusione aggiornata."

    # Presa in carico: il secondo radiologo non può scrivere né rilasciare.
    claimed = await uno.post(f"{API}/radiology/studies/{study_id}/claim")
    assert claimed.status_code == 200, claimed.text
    assert claimed.json()["assigned_radiologist_name"] == "Utente di Prova"
    conflict = await due.post(f"{API}/radiology/studies/{study_id}/claim")
    assert conflict.status_code == 409, conflict.text
    assert conflict.json()["error"]["code"] == "radiology.study_claimed"
    blocked = await due.post(
        f"{API}/radiology/studies/{study_id}/report",
        json={"findings": "Tentativo.", "impression": "Tentativo."},
    )
    assert blocked.status_code == 409, blocked.text
    release_denied = await due.post(f"{API}/radiology/studies/{study_id}/release")
    assert release_denied.status_code == 409, release_denied.text

    # Referto precedente del paziente disponibile per la copia.
    previous = await uno.get(
        f"{API}/radiology/requests/{second['id']}/previous-reports"
    )
    assert previous.status_code == 200, previous.text
    rows = previous.json()
    assert len(rows) == 1
    assert rows[0]["findings"] == "Reperti del primo esame."

    released = await uno.post(f"{API}/radiology/studies/{study_id}/release")
    assert released.status_code == 200, released.text
    assert released.json()["assigned_radiologist_id"] is None

    # Il referto copiato in "Referti" non si modifica da lì.
    reports = await admin_client.get(
        f"{API}/reports", params={"patient_id": patient["id"], "kind": "RADIOLOGY"}
    )
    assert reports.status_code == 200, reports.text
    mirror_id = reports.json()["items"][0]["id"]
    detail = await admin_client.get(f"{API}/reports/{mirror_id}")
    assert detail.json()["report"]["source_type"] == "radiology_report"
    mirror_blocked = await admin_client.post(
        f"{API}/reports/{mirror_id}/versions/1/addendum",
        json={"reason": "Modifica non consentita.", "plain_text": "Testo di prova."},
    )
    assert mirror_blocked.status_code == 409, mirror_blocked.text
    assert mirror_blocked.json()["error"]["code"] == "report.mirrored_source"

    deleted = await uno.delete(f"{API}/radiology/report-templates/{template_id}")
    assert deleted.status_code == 204, deleted.text

    await uno.aclose()
    await due.aclose()
