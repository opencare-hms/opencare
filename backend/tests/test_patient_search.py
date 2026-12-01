# SPDX-License-Identifier: AGPL-3.0-or-later
"""Ricerca pazienti: FTS5 trigram, normalizzazione e paginazione (ADR-19)."""

from __future__ import annotations

from typing import Any

import httpx

from tests.support import API


async def _create(client: httpx.AsyncClient, **overrides: Any) -> dict[str, Any]:
    payload = {
        "last_name": "D'Amico",
        "first_name": "Niccolò",
        "birth_date": "1985-05-05",
        "sex": "M",
        **overrides,
    }
    response = await client.post(f"{API}/patients", json=payload, params={"force": "true"})
    assert response.status_code == 201, response.text
    return response.json()


async def test_search_ignores_accents_and_case(admin_client: httpx.AsyncClient) -> None:
    patient = await _create(admin_client)
    for query in ("niccolo", "NICCOLÒ", "d'amico", "damico niccolo"):
        response = await admin_client.get(f"{API}/patients", params={"q": query})
        assert response.status_code == 200, response.text
        assert patient["id"] in [item["id"] for item in response.json()["items"]], query


async def test_cursor_pagination_is_stable(admin_client: httpx.AsyncClient) -> None:
    created = [
        await _create(
            admin_client,
            last_name=f"Cognome{n}",
            first_name="Nome",
            birth_date="1990-01-01",
        )
        for n in range(3)
    ]
    first = await admin_client.get(f"{API}/patients", params={"limit": 2})
    assert first.status_code == 200
    page = first.json()
    assert page["has_more"] is True
    assert len(page["items"]) == 2
    assert page["next_cursor"]

    second = await admin_client.get(
        f"{API}/patients", params={"limit": 2, "cursor": page["next_cursor"]}
    )
    assert second.status_code == 200
    remaining = second.json()
    assert remaining["has_more"] is False
    assert len(remaining["items"]) == 1

    seen = {item["id"] for item in page["items"]} | {
        item["id"] for item in remaining["items"]
    }
    assert seen == {patient["id"] for patient in created}


async def test_merged_patient_excluded_unless_requested(
    admin_client: httpx.AsyncClient,
) -> None:
    source = await _create(admin_client, last_name="Sorgente", first_name="Duplicato")
    target = await _create(
        admin_client,
        last_name="Destinazione",
        first_name="Principale",
        birth_date="1970-02-02",
        sex="F",
    )
    preview = await admin_client.post(
        f"{API}/patients/merge/preview",
        json={"source_id": source["id"], "target_id": target["id"]},
    )
    merged = await admin_client.post(
        f"{API}/patients/merge",
        json={
            "source_id": source["id"],
            "target_id": target["id"],
            "reason": "fusione di prova per la ricerca",
            "confirm_token": preview.json()["confirm_token"],
        },
    )
    assert merged.status_code == 201, merged.text

    hidden = await admin_client.get(f"{API}/patients", params={"q": "sorgente"})
    assert source["id"] not in [item["id"] for item in hidden.json()["items"]]

    visible = await admin_client.get(
        f"{API}/patients", params={"q": "sorgente", "include_merged": "true"}
    )
    assert source["id"] in [item["id"] for item in visible.json()["items"]]
