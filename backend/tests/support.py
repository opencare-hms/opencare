# SPDX-License-Identifier: AGPL-3.0-or-later
"""Costanti e helper condivisi dai test."""

from __future__ import annotations

import base64

import httpx

API = "/api/v1"
ADMIN_STRUCTURE_CODE = "SETUP01"
ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "Direzione-2026!"
TEST_KEY = base64.b64encode(b"t" * 32).decode("ascii")
USER_PASSWORD = "UserPassword-2026!"


def make_client(app) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app, raise_app_exceptions=False),
        base_url="http://testserver",
    )


async def login(
    client: httpx.AsyncClient,
    *,
    structure_code: str = ADMIN_STRUCTURE_CODE,
    username: str = ADMIN_USERNAME,
    password: str = ADMIN_PASSWORD,
) -> httpx.Response:
    response = await client.post(
        f"{API}/auth/login",
        json={
            "structure_code": structure_code,
            "username": username,
            "password": password,
        },
    )
    if response.status_code == 200:
        client.headers["Authorization"] = f"Bearer {response.json()['access_token']}"
    return response


def set_cookie(client: httpx.AsyncClient, name: str, value: str, path: str) -> None:
    client.cookies.set(name, value, domain="testserver", path=path)
