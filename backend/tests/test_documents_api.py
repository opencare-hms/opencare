# SPDX-License-Identifier: AGPL-3.0-or-later
"""Documenti e modulistica: modelli versionati, protocollo, firma, capture."""

from __future__ import annotations

from typing import Any
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import text

from tests.support import API

PNG_1PX = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGA"
    "hKmMIQAAAABJRU5ErkJggg=="
)


async def create_patient(client: httpx.AsyncClient) -> dict[str, Any]:
    response = await client.post(
        f"{API}/patients",
        json={
            "last_name": f"Documento {uuid4().hex[:6]}",
            "first_name": "Lucia",
            "birth_date": "1959-11-02",
            "sex": "F",
            "birth_place": "Noto",
            "fiscal_code": None,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def template_by_code(client: httpx.AsyncClient, code: str) -> dict[str, Any]:
    response = await client.get(f"{API}/document-templates")
    assert response.status_code == 200, response.text
    return next(item for item in response.json() if item["code"] == code)


async def create_document(
    client: httpx.AsyncClient,
    patient_id: str,
    *,
    code: str = "CONSENSO_INFORMATO",
    data: dict[str, Any] | None = None,
) -> dict[str, Any]:
    payload = {
        "patient_id": patient_id,
        "template_code": code,
        "kind": "CONSENT" if code == "CONSENSO_INFORMATO" else "OTHER",
        "data": data or {"procedure": "TC torace con contrasto"},
    }
    response = await client.post(f"{API}/documents", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


async def issued_document(
    client: httpx.AsyncClient, patient_id: str
) -> tuple[str, dict[str, Any]]:
    created = await create_document(client, patient_id)
    document_id = created["document"]["id"]
    issued = await client.post(f"{API}/documents/{document_id}/issue")
    assert issued.status_code == 200, issued.text
    return document_id, issued.json()


async def test_templates_versioning_preview_and_variables(
    admin_client: httpx.AsyncClient,
) -> None:
    templates = await admin_client.get(f"{API}/document-templates")
    assert templates.status_code == 200
    codes = {item["code"] for item in templates.json()}
    assert {
        "CONSENSO_INFORMATO",
        "CERTIFICATO_MALATTIA",
        "LETTERA_DIMISSIONE",
        "TRASFERIMENTO_STRUTTURA",
    } <= codes
    consent = await template_by_code(admin_client, "CONSENSO_INFORMATO")
    assert consent["versions"][0]["published"] is True
    assert consent["versions"][0]["variables"][0]["key"] == "procedure"

    created = await admin_client.post(
        f"{API}/document-templates",
        json={
            "code": f"PROMEMORIA_{uuid4().hex[:5]}",
            "name_key": "documents.template.memo",
            "category": "ADMINISTRATIVE",
            "language": "it",
        },
    )
    assert created.status_code == 201, created.text
    template_id = created.json()["id"]

    version = await admin_client.post(
        f"{API}/document-templates/{template_id}/versions",
        json={
            "body_jinja": "<h1>Promemoria</h1><p>{{ data.note }}</p>",
            "variables": [
                {"key": "note", "label_key": "documents.field.note", "required": True}
            ],
            "footer_html": "<small>{{ organization.name }}</small>",
        },
    )
    assert version.status_code == 201, version.text
    version_no = version.json()["version_no"]
    assert version.json()["published"] is False

    preview_draft = await admin_client.post(
        f"{API}/document-templates/{template_id}/preview",
        json={"version_no": version_no, "data": {"note": "Testo di prova"}},
    )
    assert preview_draft.status_code == 200
    assert "Testo di prova" in preview_draft.text

    published = await admin_client.post(
        f"{API}/document-templates/{template_id}/versions/{version_no}/publish"
    )
    assert published.status_code == 200
    assert published.json()["published"] is True

    variables = await admin_client.get(f"{API}/document-templates/variables")
    assert variables.status_code == 200
    keys = {item["key"] for item in variables.json()}
    assert {"patient.full_name", "organization.name", "today"} <= keys


async def test_document_issue_sign_pdf_and_rectification(
    admin_client: httpx.AsyncClient,
) -> None:
    patient = await create_patient(admin_client)
    document_id, issued = await issued_document(admin_client, patient["id"])
    protocol = issued["document"]["protocol_number"]
    assert protocol and protocol.startswith("DOC-")
    assert issued["document"]["status"] == "ISSUED"
    assert issued["current_version"]["status"] == "ISSUED"
    assert "TC torace" in issued["current_version"]["rendered_html"]

    pdf = await admin_client.get(f"{API}/documents/{document_id}/pdf")
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF-1.4")
    assert pdf.headers["x-document-sha256"] == issued["artifact"]["sha256"]

    unsupported = await admin_client.post(
        f"{API}/documents/{document_id}/sign", json={"signature_method": "OTP"}
    )
    assert unsupported.status_code == 422
    assert unsupported.json()["error"]["code"] == "document.signature_method_unavailable"

    signed = await admin_client.post(
        f"{API}/documents/{document_id}/sign", json={"signature_method": "SIMPLE"}
    )
    assert signed.status_code == 200, signed.text
    signature = signed.json()["signature"]
    assert signature["document_hash"] == issued["current_version"]["body_hash"]
    assert signed.json()["artifact"]["sha256"] != issued["artifact"]["sha256"]

    detail = await admin_client.get(f"{API}/documents/{document_id}")
    assert detail.json()["document"]["status"] == "SIGNED"
    assert detail.json()["signature"]["signature_method"] == "SIMPLE"
    assert detail.json()["document"]["protocol_number"] == protocol

    reissue = await admin_client.post(f"{API}/documents/{document_id}/issue")
    assert reissue.status_code == 409

    rectified = await admin_client.post(
        f"{API}/documents/{document_id}/versions",
        json={
            "reason": "Correzione del consenso dopo chiarimento del paziente.",
            "data": {"procedure": "TC torace con contrasto"},
        },
    )
    assert rectified.status_code == 201, rectified.text
    assert rectified.json()["version_no"] == 2
    assert rectified.json()["status"] == "RECTIFIED"
    assert rectified.json()["rectification_reason"].startswith("Correzione")

    versions = await admin_client.get(f"{API}/documents/{document_id}/versions")
    assert [item["status"] for item in versions.json()] == ["SIGNED", "RECTIFIED"]
    old_pdf = await admin_client.get(
        f"{API}/documents/{document_id}/pdf", params={"version_no": 1}
    )
    assert old_pdf.status_code == 200

    listed = await admin_client.get(
        f"{API}/documents", params={"protocol": protocol, "status": "RECTIFIED"}
    )
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()["items"]] == [document_id]


async def test_cancel_required_variables_and_capture(
    admin_client: httpx.AsyncClient, app, user_factory
) -> None:
    patient = await create_patient(admin_client)
    missing = await admin_client.post(
        f"{API}/documents",
        json={"patient_id": patient["id"], "template_code": "CONSENSO_INFORMATO"},
    )
    assert missing.status_code == 422
    assert missing.json()["error"]["code"] == "document.variables_missing"

    draft = await create_document(admin_client, patient["id"])
    draft_id = draft["document"]["id"]
    capture = await admin_client.post(
        f"{API}/documents/{draft_id}/signature-capture",
        json={"image_base64": PNG_1PX, "device_info": "tablet-reparto-01"},
    )
    assert capture.status_code == 201, capture.text
    capture_id = capture.json()["id"]
    assert capture.json()["image_path"].endswith(".png")

    await admin_client.post(f"{API}/documents/{draft_id}/issue")
    signed = await admin_client.post(
        f"{API}/documents/{draft_id}/sign",
        json={"signature_method": "SIMPLE", "capture_id": capture_id},
    )
    assert signed.status_code == 200, signed.text
    assert signed.json()["signature"]["capture_id"] == capture_id

    cancelled_doc = await create_document(admin_client, patient["id"])
    cancelled_id = cancelled_doc["document"]["id"]
    cancel = await admin_client.post(
        f"{API}/documents/{cancelled_id}/cancel",
        json={"reason": "Modulo aperto per errore, nessun contenuto clinico."},
    )
    assert cancel.status_code == 200, cancel.text
    assert cancel.json()["status"] == "CANCELLED"

    await user_factory("medico.documenti", ["medical_director"])
    from tests.support import USER_PASSWORD, login, make_client

    doctor = make_client(app)
    try:
        response = await login(doctor, username="medico.documenti", password=USER_PASSWORD)
        assert response.status_code == 200, response.text
        forbidden = await doctor.post(
            f"{API}/document-templates",
            json={"code": "NON_AUTORIZZATO", "category": "CLINICAL"},
        )
        assert forbidden.status_code == 403
        other_patient = await create_patient(admin_client)
        _, other = await issued_document(admin_client, other_patient["id"])
        mismatch = await admin_client.post(
            f"{API}/documents/{other['document']['id']}/sign",
            json={"signature_method": "SIMPLE", "capture_id": capture_id},
        )
        assert mismatch.status_code == 409
        assert (
            mismatch.json()["error"]["code"] == "document.capture_patient_mismatch"
        )
    finally:
        await doctor.aclose()


async def test_issued_version_is_immutable_in_database(
    admin_client: httpx.AsyncClient, app
) -> None:
    patient = await create_patient(admin_client)
    document_id, _ = await issued_document(admin_client, patient["id"])
    async with app.state.db.session() as session:
        with pytest.raises(Exception):  # noqa: B017 - trigger SQLite
            await session.execute(
                text(
                    "UPDATE document_versions SET status = 'DRAFT' "
                    "WHERE document_id = :document_id"
                ),
                {"document_id": document_id},
            )
            await session.commit()
