# SPDX-License-Identifier: AGPL-3.0-or-later
"""Refertazione: ciclo di vita, firma, PDF, addendum, annullamento, consegne."""

from __future__ import annotations

from typing import Any
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import text

from tests.support import API, USER_PASSWORD, login, make_client

CONTENT = {
    "sections": [
        {"title": "Reperti", "text": "Nodulo ipodenso di 12 mm al lobo destro."},
        {"title": "Conclusione", "text": "Da correlare con esami precedenti."},
    ]
}


async def create_patient(client: httpx.AsyncClient) -> dict[str, Any]:
    response = await client.post(
        f"{API}/patients",
        json={
            "last_name": f"Referto {uuid4().hex[:6]}",
            "first_name": "Elena",
            "birth_date": "1968-03-14",
            "sex": "F",
            "birth_place": "Siracusa",
            "fiscal_code": None,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def create_report(
    client: httpx.AsyncClient, patient_id: str, **overrides: Any
) -> dict[str, Any]:
    payload = {
        "patient_id": patient_id,
        "kind": "RADIOLOGY",
        "content": CONTENT,
        "plain_text": "Esame radiologico del torace senza contrasto.",
        "diagnosis": "Nodulo polmonare da approfondire",
        "icd10_code": "R91.1",
        **overrides,
    }
    response = await client.post(f"{API}/reports", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


async def doctor_client(app) -> httpx.AsyncClient:
    client = make_client(app)
    response = await login(client, username="medico.referti", password=USER_PASSWORD)
    assert response.status_code == 200, response.text
    return client


async def submitted_report(
    admin: httpx.AsyncClient,
) -> tuple[str, int, dict[str, Any]]:
    patient = await create_patient(admin)
    created = await create_report(admin, patient["id"])
    report_id = created["report"]["id"]
    version = created["current_version"]["version_no"]
    patch = await admin.patch(
        f"{API}/reports/{report_id}/versions/{version}",
        json={"plain_text": "Reperti aggiornati dopo confronto con TC precedente."},
    )
    assert patch.status_code == 200, patch.text
    submit = await admin.post(f"{API}/reports/{report_id}/versions/{version}/submit")
    assert submit.status_code == 200, submit.text
    return report_id, version, patient


async def validate_as_doctor(
    doctor: httpx.AsyncClient, report_id: str, version: int
) -> None:
    response = await doctor.post(
        f"{API}/reports/{report_id}/versions/{version}/validate"
    )
    assert response.status_code == 200, response.text


async def test_report_lifecycle_signature_pdf_and_verify(
    admin_client: httpx.AsyncClient, app, user_factory
) -> None:
    await user_factory("medico.referti", ["medical_director"])
    doctor = await doctor_client(app)
    try:
        report_id, version, _patient = await submitted_report(admin_client)
        self_validation = await admin_client.post(
            f"{API}/reports/{report_id}/versions/{version}/validate"
        )
        assert self_validation.status_code == 409
        assert self_validation.json()["error"]["code"] == "report.validator_must_differ"
        await validate_as_doctor(doctor, report_id, version)

        signature = await doctor.post(
            f"{API}/reports/{report_id}/versions/{version}/sign",
            json={"signature_method": "SIMPLE"},
        )
        assert signature.status_code == 200, signature.text
        body = signature.json()
        assert body["signature"]["hash_algorithm"] == "SHA-256"
        assert len(body["signature"]["document_hash"]) == 64

        detail = await admin_client.get(f"{API}/reports/{report_id}")
        assert detail.status_code == 200
        report = detail.json()
        assert report["report"]["status"] == "SIGNED"
        assert report["current_version"]["status"] == "SIGNED"
        assert report["artifact"]["sha256"] == body["artifact"]["sha256"]

        pdf = await admin_client.get(
            f"{API}/reports/{report_id}/versions/{version}/pdf"
        )
        assert pdf.status_code == 200
        assert pdf.headers["content-type"] == "application/pdf"
        assert pdf.content.startswith(b"%PDF-1.4")
        assert len(pdf.content) == body["artifact"]["size_bytes"]

        verification = await admin_client.get(
            f"{API}/reports/{report_id}/versions/{version}/verify"
        )
        assert verification.status_code == 200, verification.text
        checked = verification.json()
        assert checked["hash_matches"] is True
        assert checked["signature_hash_matches"] is True
        assert checked["artifact_matches"] is True

        patch = await admin_client.patch(
            f"{API}/reports/{report_id}/versions/{version}",
            json={"plain_text": "Tentativo di modifica dopo la firma."},
        )
        assert patch.status_code == 409
        assert patch.json()["error"]["code"] == "report.version_immutable"

        # Seconda versione di un referto validato ma non firmato: OTP assente.
        patient = await create_patient(admin_client)
        another = await create_report(admin_client, patient["id"])
        other_id = another["report"]["id"]
        await admin_client.post(f"{API}/reports/{other_id}/versions/1/submit")
        await doctor.post(f"{API}/reports/{other_id}/versions/1/validate")
        unsupported = await doctor.post(
            f"{API}/reports/{other_id}/versions/1/sign",
            json={"signature_method": "OTP"},
        )
        assert unsupported.status_code == 422
        assert (
            unsupported.json()["error"]["code"]
            == "report.signature_method_unavailable"
        )
    finally:
        await doctor.aclose()


async def test_addendum_preserves_signed_version(
    admin_client: httpx.AsyncClient, app, user_factory
) -> None:
    await user_factory("medico.referti", ["medical_director"])
    doctor = await doctor_client(app)
    try:
        report_id, version, _ = await submitted_report(admin_client)
        await validate_as_doctor(doctor, report_id, version)
        signed = await doctor.post(
            f"{API}/reports/{report_id}/versions/{version}/sign",
            json={"signature_method": "SIMPLE"},
        )
        assert signed.status_code == 200, signed.text
        addendum = await admin_client.post(
            f"{API}/reports/{report_id}/versions/{version}/addendum",
            json={
                "reason": "Integrazione richiesta dal clinico curante dopo rivalutazione.",
                "plain_text": "Addendum: si consiglia TC ad alta risoluzione entro 30 giorni.",
            },
        )
        assert addendum.status_code == 201, addendum.text
        version_two = addendum.json()
        assert version_two["version_no"] == 2
        assert version_two["status"] == "RECTIFIED"
        assert version_two["addendum_of_version_id"]

        versions = await admin_client.get(f"{API}/reports/{report_id}/versions")
        assert [item["status"] for item in versions.json()] == ["SIGNED", "RECTIFIED"]
        old_pdf = await admin_client.get(
            f"{API}/reports/{report_id}/versions/{version}/pdf"
        )
        assert old_pdf.status_code == 200
        verification = await admin_client.get(
            f"{API}/reports/{report_id}/versions/2/verify"
        )
        assert verification.json()["hash_matches"] is True
    finally:
        await doctor.aclose()


async def test_cancel_draft_and_deliveries(
    admin_client: httpx.AsyncClient, app, user_factory
) -> None:
    patient = await create_patient(admin_client)
    created = await create_report(admin_client, patient["id"])
    report_id = created["report"]["id"]
    early = await admin_client.post(
        f"{API}/reports/{report_id}/deliveries", json={"channel": "PORTAL"}
    )
    assert early.status_code == 409
    cancel = await admin_client.post(
        f"{API}/reports/{report_id}/versions/1/cancel",
        json={"reason": "Richiesta errata: paziente sbagliato."},
    )
    assert cancel.status_code == 200, cancel.text
    assert cancel.json()["status"] == "CANCELLED"
    again = await admin_client.post(
        f"{API}/reports/{report_id}/versions/1/cancel",
        json={"reason": "Secondo annullamento non ammesso."},
    )
    assert again.status_code == 409

    await user_factory("medico.referti", ["medical_director"])
    doctor = await doctor_client(app)
    try:
        signed_id, version, _ = await submitted_report(admin_client)
        await validate_as_doctor(doctor, signed_id, version)
        sign = await doctor.post(
            f"{API}/reports/{signed_id}/versions/{version}/sign",
            json={"signature_method": "SIMPLE"},
        )
        assert sign.status_code == 200
        delivery = await admin_client.post(
            f"{API}/reports/{signed_id}/deliveries",
            json={
                "channel": "PORTAL",
                "recipient": "paziente@example.test",
                "acknowledgement": "Consegna telematica registrata",
            },
        )
        assert delivery.status_code == 201, delivery.text
        assert delivery.json()["recipient"] == "paziente@example.test"
        listed = await admin_client.get(f"{API}/reports/{signed_id}/deliveries")
        assert len(listed.json()) == 1
    finally:
        await doctor.aclose()


async def test_templates_preview_and_filters(admin_client: httpx.AsyncClient) -> None:
    templates = await admin_client.get(f"{API}/reports/templates")
    assert templates.status_code == 200
    codes = {item["code"] for item in templates.json()}
    assert {"RAD_DEFAULT", "LAB_DEFAULT", "PS_DEFAULT", "DIM_DEFAULT"} <= codes
    radiology = next(item for item in templates.json() if item["code"] == "RAD_DEFAULT")
    assert radiology["variables"][0]["key"] == "findings"

    preview = await admin_client.post(
        f"{API}/reports/preview",
        json={"template_id": radiology["id"], "content": CONTENT},
    )
    assert preview.status_code == 200
    assert preview.content.startswith(b"%PDF-1.4")

    patient = await create_patient(admin_client)
    created = await create_report(admin_client, patient["id"])
    listed = await admin_client.get(
        f"{API}/reports", params={"patient_id": patient["id"], "kind": "RADIOLOGY"}
    )
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()["items"]] == [created["report"]["id"]]


async def test_signed_version_is_immutable_in_database(
    admin_client: httpx.AsyncClient, app, user_factory
) -> None:
    await user_factory("medico.referti", ["medical_director"])
    doctor = await doctor_client(app)
    try:
        report_id, version, _ = await submitted_report(admin_client)
        await validate_as_doctor(doctor, report_id, version)
        sign = await doctor.post(
            f"{API}/reports/{report_id}/versions/{version}/sign",
            json={"signature_method": "SIMPLE"},
        )
        assert sign.status_code == 200, sign.text
        async with app.state.db.session() as session:
            with pytest.raises(Exception):  # noqa: B017 - trigger SQLite
                await session.execute(
                    text(
                        "UPDATE report_versions SET status = 'DRAFT' "
                        "WHERE report_id = :report_id"
                    ),
                    {"report_id": report_id},
                )
                await session.commit()
    finally:
        await doctor.aclose()
