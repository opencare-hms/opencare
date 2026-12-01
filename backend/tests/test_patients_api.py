# SPDX-License-Identifier: AGPL-3.0-or-later
"""Integrazione HTTP dell'anagrafica pazienti (Fase 2)."""

from __future__ import annotations

from typing import Any

import httpx
import pytest

from tests.support import API, USER_PASSWORD, login, make_client

MONTI_CF = "MRTMTT25D09F205Z"
BASE = {
    "last_name": "Monti",
    "first_name": "Mario",
    "birth_date": "1925-04-09",
    "sex": "M",
    "birth_place": "Milano",
    "fiscal_code": MONTI_CF,
}


async def create_patient(client: httpx.AsyncClient, **overrides: Any) -> dict[str, Any]:
    payload = {**BASE, **overrides}
    response = await client.post(f"{API}/patients", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


async def test_create_patient_returns_chart_identifiers_and_etag(
    admin_client: httpx.AsyncClient,
) -> None:
    create_patient_response = await admin_client.post(f"{API}/patients", json=BASE)
    assert create_patient_response.status_code == 201, create_patient_response.text
    assert create_patient_response.headers["etag"].startswith('"')
    body = create_patient_response.json()

    assert body["chart_number"].startswith("CART-")
    assert body["status"] == "ACTIVE"
    assert body["identity_confirmed"] is True
    assert body["fiscal_code"] == MONTI_CF
    assert body["version"] == 1
    assert [item["kind"] for item in body["identifiers"]] == ["FISCAL_CODE"]
    assert body["identifiers"][0]["value"] == MONTI_CF

    audit = await admin_client.get(f"{API}/admin/audit-log", params={"action": "patient.created"})
    assert audit.status_code == 200
    assert audit.json()["items"][0]["entity_id"] == body["id"]


async def test_duplicate_suspected_and_forced_creation(
    admin_client: httpx.AsyncClient,
) -> None:
    await create_patient(admin_client)
    duplicate = await admin_client.post(
        f"{API}/patients",
        json={"last_name": "Monti", "first_name": "Mario", "birth_date": "1925-04-09"},
    )
    assert duplicate.status_code == 409
    error = duplicate.json()["error"]
    assert error["code"] == "patient.duplicate_suspected"
    assert error["params"]["candidates"][0]["score"] >= 60

    forced = await admin_client.post(
        f"{API}/patients",
        params={"force": "true"},
        json={"last_name": "Monti", "first_name": "Mario", "birth_date": "1925-04-09"},
    )
    assert forced.status_code == 201, forced.text


async def test_duplicate_fiscal_code_never_forced(admin_client: httpx.AsyncClient) -> None:
    await create_patient(admin_client)
    response = await admin_client.post(
        f"{API}/patients", params={"force": "true"}, json=BASE
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "patient.identifier_taken"


async def test_search_by_partial_name_and_fiscal_code(
    admin_client: httpx.AsyncClient,
) -> None:
    patient = await create_patient(admin_client)
    await create_patient(
        admin_client,
        last_name="Bianchi",
        first_name="Lucia",
        fiscal_code=None,
        birth_date="1980-10-10",
        sex="F",
    )

    by_name = await admin_client.get(f"{API}/patients", params={"q": "mont"})
    assert by_name.status_code == 200
    assert [item["id"] for item in by_name.json()["items"]] == [patient["id"]]

    by_full_name = await admin_client.get(f"{API}/patients", params={"q": "monti mario"})
    assert [item["id"] for item in by_full_name.json()["items"]] == [patient["id"]]

    by_cf = await admin_client.get(f"{API}/patients", params={"q": MONTI_CF.lower()})
    assert by_cf.json()["items"][0]["id"] == patient["id"]

    by_sex = await admin_client.get(f"{API}/patients", params={"sex": "F"})
    assert len(by_sex.json()["items"]) == 1
    assert by_sex.json()["items"][0]["last_name"] == "Bianchi"

    by_year = await admin_client.get(f"{API}/patients", params={"birth_year": 1925})
    assert len(by_year.json()["items"]) == 1


async def test_search_short_query_falls_back_to_prefix(
    admin_client: httpx.AsyncClient,
) -> None:
    patient = await create_patient(admin_client)
    response = await admin_client.get(f"{API}/patients", params={"q": "mo"})
    assert response.status_code == 200
    assert [item["id"] for item in response.json()["items"]] == [patient["id"]]


async def test_provisional_patient_and_identity_confirmation(
    admin_client: httpx.AsyncClient,
) -> None:
    provisional = await admin_client.post(
        f"{API}/patients/provisional", json={"sex": "F"}
    )
    assert provisional.status_code == 201, provisional.text
    body = provisional.json()
    assert body["is_provisional"] is True
    assert body["identity_confirmed"] is False
    assert body["last_name"] == "SCONOSCIUTO"
    assert body["provisional_code"].startswith("SCON-")

    confirmed = await admin_client.post(
        f"{API}/patients/{body['id']}/confirm-identity",
        json={
            "last_name": "Greco",
            "first_name": "Anna",
            "birth_date": "1990-02-11",
            "sex": "F",
            "fiscal_code": "MRTMTT25D09F205Z",
        },
    )
    assert confirmed.status_code == 200, confirmed.text
    detail = confirmed.json()
    assert detail["is_provisional"] is False
    assert detail["identity_confirmed"] is True
    assert detail["last_name"] == "Greco"
    assert detail["fiscal_code"] == MONTI_CF
    assert detail["provisional_code"].startswith("SCON-")

    again = await admin_client.post(
        f"{API}/patients/{body['id']}/confirm-identity",
        json={"last_name": "Greco", "first_name": "Anna"},
    )
    assert again.status_code == 422
    assert again.json()["error"]["code"] == "patient.not_provisional"


async def test_patch_requires_if_match_and_bumps_version(
    admin_client: httpx.AsyncClient,
) -> None:
    patient = await create_patient(admin_client)

    missing = await admin_client.patch(
        f"{API}/patients/{patient['id']}", json={"first_name": "Mario Luigi"}
    )
    assert missing.status_code == 412
    assert missing.json()["error"]["code"] == "patient.precondition_required"

    stale = await admin_client.patch(
        f"{API}/patients/{patient['id']}",
        headers={"If-Match": f'"{patient["id"]}-99"'},
        json={"first_name": "Mario Luigi"},
    )
    assert stale.status_code == 412
    assert stale.json()["error"]["code"] == "patient.version_mismatch"

    updated = await admin_client.patch(
        f"{API}/patients/{patient['id']}",
        headers={"If-Match": f'"{patient["id"]}-1"'},
        json={"first_name": "Mario Luigi", "phone": "+39 095 123456"},
    )
    assert updated.status_code == 200, updated.text
    body = updated.json()
    assert body["first_name"] == "Mario Luigi"
    assert body["phone"] == "+39 095 123456"
    assert body["version"] == 2

    not_editable = await admin_client.patch(
        f"{API}/patients/{patient['id']}",
        headers={"If-Match": f'"{patient["id"]}-2"'},
        json={"status": "DECEASED"},
    )
    assert not_editable.status_code == 422
    assert not_editable.json()["error"]["code"] == "patient.field_not_editable"


async def test_identifiers_add_void_and_uniqueness(
    admin_client: httpx.AsyncClient,
) -> None:
    dead = await create_patient(
        admin_client,
        last_name="Verdi",
        first_name="Giuseppe",
        fiscal_code=None,
        birth_date="1950-03-02",
    )
    other = await create_patient(
        admin_client,
        last_name="Neri",
        first_name="Paola",
        fiscal_code=None,
        birth_date="1970-07-07",
    )

    added = await admin_client.post(
        f"{API}/patients/{dead['id']}/identifiers",
        json={"kind": "fiscal_code", "value": MONTI_CF},
    )
    assert added.status_code == 201, added.text
    assert added.json()["kind"] == "FISCAL_CODE"

    taken = await admin_client.post(
        f"{API}/patients/{other['id']}/identifiers",
        json={"kind": "FISCAL_CODE", "value": MONTI_CF},
    )
    assert taken.status_code == 409
    assert taken.json()["error"]["code"] == "patient.identifier_taken"

    invalid = await admin_client.post(
        f"{API}/patients/{other['id']}/identifiers",
        json={"kind": "FISCAL_CODE", "value": "NONVALIDO"},
    )
    assert invalid.status_code == 422
    assert invalid.json()["error"]["code"] == "patient.identifier_invalid"

    detail = await admin_client.get(f"{API}/patients/{dead['id']}")
    assert detail.json()["fiscal_code"] == MONTI_CF

    voided = await admin_client.request(
        "DELETE",
        f"{API}/patients/{dead['id']}/identifiers/{added.json()['id']}",
        json={"reason": "tessera sostituita dal paziente"},
    )
    assert voided.status_code == 200, voided.text
    assert voided.json()["voided_at"] is not None

    detail = await admin_client.get(f"{API}/patients/{dead['id']}")
    assert detail.json()["fiscal_code"] is None
    assert detail.json()["identifiers"] == []


async def test_alerts_banner_and_closure(admin_client: httpx.AsyncClient) -> None:
    patient = await create_patient(admin_client, fiscal_code=None)
    created = await admin_client.post(
        f"{API}/patients/{patient['id']}/alerts",
        json={
            "kind": "ALLERGY",
            "severity": "CRITICAL",
            "description": "Allergia a penicillina, reazione anafilattica",
        },
    )
    assert created.status_code == 201, created.text
    assert created.json()["active"] is True

    active = await admin_client.get(
        f"{API}/patients/{patient['id']}/alerts", params={"active_only": "true"}
    )
    assert len(active.json()) == 1

    closed = await admin_client.patch(
        f"{API}/patients/{patient['id']}/alerts/{created.json()['id']}",
        json={"reason": "errore di inserimento, verificato con il paziente"},
    )
    assert closed.status_code == 200, closed.text
    assert closed.json()["active"] is False
    assert closed.json()["close_reason"].startswith("errore")

    active = await admin_client.get(
        f"{API}/patients/{patient['id']}/alerts", params={"active_only": "true"}
    )
    assert active.json() == []


async def test_consent_grant_and_revocation(admin_client: httpx.AsyncClient) -> None:
    patient = await create_patient(admin_client)
    granted = await admin_client.post(
        f"{API}/patients/{patient['id']}/consents",
        json={"kind": "TREATMENT", "version": "2026-01"},
    )
    assert granted.status_code == 201, granted.text
    assert granted.json()["revoked_at"] is None

    revoked = await admin_client.post(
        f"{API}/patients/{patient['id']}/consents",
        json={"kind": "TREATMENT", "granted": False},
    )
    assert revoked.status_code == 201, revoked.text
    assert revoked.json()["id"] == granted.json()["id"]
    assert revoked.json()["revoked_at"] is not None

    again = await admin_client.post(
        f"{API}/patients/{patient['id']}/consents",
        json={"kind": "TREATMENT", "granted": False},
    )
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "patient.consent_not_found"


async def test_status_override_and_append_only_history(
    admin_client: httpx.AsyncClient,
) -> None:
    patient = await create_patient(admin_client)

    missing_reason = await admin_client.put(
        f"{API}/patients/{patient['id']}/status",
        json={"location_type": "IN_ER", "clinical_condition": "CRITICAL"},
    )
    assert missing_reason.status_code == 400
    assert missing_reason.json()["error"]["code"] == "request.invalid"

    first = await admin_client.put(
        f"{API}/patients/{patient['id']}/status",
        json={
            "location_type": "IN_ER",
            "clinical_condition": "CRITICAL",
            "reason": "accettazione in pronto soccorso per dolore toracico",
        },
    )
    assert first.status_code == 200, first.text
    assert first.json()["location_type"] == "IN_ER"

    second = await admin_client.put(
        f"{API}/patients/{patient['id']}/status",
        json={
            "location_type": "ADMITTED",
            "clinical_condition": "OBSERVATION",
            "reason": "trasferimento in medicina interna dopo valutazione",
        },
    )
    assert second.status_code == 200, second.text

    history = await admin_client.get(f"{API}/patients/{patient['id']}/status/history")
    assert history.status_code == 200
    rows = history.json()
    assert len(rows) == 2
    assert rows[0]["location_type"] == "ADMITTED"
    assert rows[0]["to_at"] is None
    assert rows[1]["to_at"] is not None
    assert rows[1]["source_event"] == "manual_override"


async def test_merge_preview_execute_and_undo(
    admin_client: httpx.AsyncClient,
) -> None:
    source = await create_patient(admin_client)
    target = await create_patient(
        admin_client,
        last_name="Bianchi",
        first_name="Lucia",
        fiscal_code=None,
        birth_date="1980-10-10",
        sex="F",
    )

    preview = await admin_client.post(
        f"{API}/patients/merge/preview",
        json={"source_id": source["id"], "target_id": target["id"]},
    )
    assert preview.status_code == 200, preview.text
    token = preview.json()["confirm_token"]
    assert preview.json()["counts"]["identifiers"] == 1

    wrong_token = await admin_client.post(
        f"{API}/patients/merge",
        json={
            "source_id": source["id"],
            "target_id": target["id"],
            "reason": "duplicato accertato allo sportello",
            "confirm_token": "0" * 32,
        },
    )
    assert wrong_token.status_code == 422
    assert wrong_token.json()["error"]["code"] == "patient.merge_token_invalid"

    merged = await admin_client.post(
        f"{API}/patients/merge",
        json={
            "source_id": source["id"],
            "target_id": target["id"],
            "reason": "duplicato accertato allo sportello",
            "confirm_token": token,
        },
    )
    assert merged.status_code == 201, merged.text
    merge_id = merged.json()["id"]

    source_detail = await admin_client.get(f"{API}/patients/{source['id']}")
    assert source_detail.json()["status"] == "MERGED"
    assert source_detail.json()["merged_into_id"] == target["id"]

    target_detail = await admin_client.get(f"{API}/patients/{target['id']}")
    assert target_detail.json()["fiscal_code"] == MONTI_CF
    assert [item["kind"] for item in target_detail.json()["identifiers"]] == [
        "FISCAL_CODE"
    ]

    undone = await admin_client.post(
        f"{API}/patients/merge/{merge_id}/undo",
        json={"reason": "fusione errata, ripristino delle due cartelle"},
    )
    assert undone.status_code == 200, undone.text
    assert undone.json()["undone_at"] is not None

    source_detail = await admin_client.get(f"{API}/patients/{source['id']}")
    assert source_detail.json()["status"] == "ACTIVE"
    assert source_detail.json()["merged_into_id"] is None
    assert source_detail.json()["fiscal_code"] == MONTI_CF

    target_detail = await admin_client.get(f"{API}/patients/{target['id']}")
    assert target_detail.json()["fiscal_code"] is None
    assert target_detail.json()["identifiers"] == []

    repeat = await admin_client.post(
        f"{API}/patients/merge/{merge_id}/undo", json={}
    )
    assert repeat.status_code == 409


async def test_anonymization_clears_identifiers_and_keeps_chart(
    admin_client: httpx.AsyncClient,
) -> None:
    patient = await create_patient(admin_client)
    chart_number = patient["chart_number"]

    anonymized = await admin_client.post(
        f"{API}/patients/{patient['id']}/gdpr/anonymize",
        json={"reason": "istanza di cancellazione presentata dall'interessato"},
    )
    assert anonymized.status_code == 200, anonymized.text
    assert anonymized.json()["status"] == "ANONYMIZED"
    assert anonymized.json()["chart_number"] == chart_number
    assert anonymized.json()["last_name"] == "ANONIMO"

    detail = await admin_client.get(f"{API}/patients/{patient['id']}")
    body = detail.json()
    assert body["fiscal_code"] is None
    assert body["phone"] is None
    assert body["birth_date"] is None
    assert body["identifiers"] == []
    assert body["anonymized_at"] is not None

    again = await admin_client.post(
        f"{API}/patients/{patient['id']}/gdpr/anonymize",
        json={"reason": "seconda richiesta di cancellazione"},
    )
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "patient.already_anonymized"


async def test_patient_endpoints_require_permission(
    app, admin_client: httpx.AsyncClient, user_factory
) -> None:
    await user_factory("auditor", ["readonly_auditor"])
    async with make_client(app) as auditor:
        assert (await login(auditor, username="auditor", password=USER_PASSWORD)).status_code == 200
        forbidden = await auditor.get(f"{API}/patients")
        assert forbidden.status_code == 403
        assert forbidden.json()["error"]["code"] == "auth.forbidden"
        assert forbidden.json()["error"]["params"]["permission"] == "patient.read"


@pytest.mark.parametrize("query", ["", "   "])
async def test_empty_search_lists_patients(
    admin_client: httpx.AsyncClient, query: str
) -> None:
    await create_patient(admin_client)
    response = await admin_client.get(f"{API}/patients", params={"q": query})
    assert response.status_code == 200
    assert len(response.json()["items"]) == 1
