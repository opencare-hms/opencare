# SPDX-License-Identifier: AGPL-3.0-or-later
"""Test del portale VPN: login senza codice struttura e download .conf."""

from __future__ import annotations

import pytest
from httpx import AsyncClient

from tests.support import ADMIN_PASSWORD, ADMIN_USERNAME, API


@pytest.mark.asyncio
async def test_vpn_portal_login_and_config(
    app, client: AsyncClient, settings, tmp_path
) -> None:
    vpn_dir = tmp_path / "vpn-clients"
    vpn_dir.mkdir()
    settings.vpn_client_dir = str(vpn_dir)

    # Credenziali sbagliate: 401.
    bad = await client.post(
        f"{API}/vpn/login",
        json={"username": ADMIN_USERNAME, "password": "sbagliata-12345"},
    )
    assert bad.status_code == 401
    assert bad.json()["error"]["code"] == "auth.invalid_credentials"

    # Utente inesistente: stesso errore.
    unknown = await client.post(
        f"{API}/vpn/login",
        json={"username": "nessuno", "password": "qualsiasi-12345"},
    )
    assert unknown.status_code == 401

    # Login con soli nome utente e password (senza codice struttura).
    ok = await client.post(
        f"{API}/vpn/login",
        json={"username": ADMIN_USERNAME, "password": ADMIN_PASSWORD},
    )
    assert ok.status_code == 200, ok.text
    body = ok.json()
    assert body["username"] == ADMIN_USERNAME
    token = body["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Senza token la configurazione non si scarica.
    missing_token = await client.get(f"{API}/vpn/config")
    assert missing_token.status_code == 401

    # Dispositivo non ancora creato: 404 con codice chiaro.
    no_device = await client.get(f"{API}/vpn/config", headers=headers)
    assert no_device.status_code == 404
    assert no_device.json()["error"]["code"] == "vpn.device_not_found"

    # Con il file <utente>.conf pubblicato: configurazione, QR e nome file.
    conf = (
        "[Interface]\n"
        "PrivateKey = chiave-di-prova\n"
        "Address = 10.66.66.2/32\n\n"
        "[Peer]\n"
        "PublicKey = server\n"
        "Endpoint = opencare.example.org:51820\n"
        "AllowedIPs = 10.66.66.0/24\n"
    )
    (vpn_dir / f"{ADMIN_USERNAME}.conf").write_text(conf, encoding="utf-8")

    got = await client.get(f"{API}/vpn/config", headers=headers)
    assert got.status_code == 200, got.text
    data = got.json()
    assert data["device"] == ADMIN_USERNAME
    assert data["filename"] == f"{ADMIN_USERNAME}.conf"
    assert data["config"] == conf
    assert data["qr_svg"].startswith("<svg")
