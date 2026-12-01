# SPDX-License-Identifier: AGPL-3.0-or-later
"""Gestione strutture: creazione da Admin Setup, codice di accesso e isolamento."""

from __future__ import annotations

from tests.support import API, login, make_client

NEW_ADMIN_PASSWORD = "Struttura-2026!"


async def test_setup_creates_structure_with_first_admin(admin_client, app) -> None:
    response = await admin_client.post(
        f"{API}/admin/structures",
        json={
            "code": "osp02",
            "name": "Ospedale Nord",
            "admin_username": "Setup.Nord",
            "admin_full_name": "Amministratore Nord",
            "password": NEW_ADMIN_PASSWORD,
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["structure"]["code"] == "OSP02"
    assert body["structure"]["name"] == "Ospedale Nord"
    assert body["admin_username"] == "setup.nord"
    assert body["temporary_password"] == NEW_ADMIN_PASSWORD

    async with make_client(app) as nord:
        signed_in = await login(
            nord,
            structure_code="OSP02",
            username="setup.nord",
            password=NEW_ADMIN_PASSWORD,
        )
        assert signed_in.status_code == 200, signed_in.text
        assert signed_in.json()["user"]["structure"]["name"] == "Ospedale Nord"
        assert signed_in.json()["user"]["must_change_password"] is True

        # Un amministratore di una struttura normale non crea altre strutture.
        forbidden = await nord.get(f"{API}/admin/structures")
        assert forbidden.status_code == 403
        assert forbidden.json()["error"]["code"] == "admin.structures.forbidden"


async def test_structure_codes_are_unique(admin_client) -> None:
    payload = {
        "code": "SETUP01",
        "name": "Duplicata",
        "admin_username": "admin.dup",
        "admin_full_name": "Duplicata",
        "password": NEW_ADMIN_PASSWORD,
    }
    response = await admin_client.post(f"{API}/admin/structures", json=payload)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "admin.structure_code_taken"


async def test_users_are_listed_per_structure(admin_client, app) -> None:
    created = await admin_client.post(
        f"{API}/admin/structures",
        json={
            "code": "OSP03",
            "name": "Ospedale Sud",
            "admin_username": "admin.sud",
            "admin_full_name": "Amministratore Sud",
            "password": NEW_ADMIN_PASSWORD,
        },
    )
    assert created.status_code == 201, created.text

    listing = await admin_client.get(f"{API}/admin/users")
    assert listing.status_code == 200
    usernames = {user["username"] for user in listing.json()["items"]}
    assert "admin.sud" not in usernames
    assert "admin" in usernames
