# SPDX-License-Identifier: AGPL-3.0-or-later
"""Flussi di autenticazione via API."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from opencare.core.crypto import KeyRing
from opencare.core.security import create_access_token
from opencare.db.models import User
from opencare.repositories.sessions import SessionRepository
from tests.support import (
    ADMIN_PASSWORD,
    ADMIN_STRUCTURE_CODE,
    ADMIN_USERNAME,
    API,
    login,
    make_client,
)


def _csrf(client) -> str:
    value = client.cookies.get("opencare_csrf")
    assert value
    return value


async def test_login_returns_user_permissions_and_cookies(client) -> None:
    response = await login(client)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == 900
    assert body["user"]["username"] == ADMIN_USERNAME
    assert body["user"]["structure"]["code"] == ADMIN_STRUCTURE_CODE
    assert body["user"]["structure"]["name"] == "Admin Setup"
    assert body["user"]["must_change_password"] is True
    assert "admin.users.write" in body["user"]["permissions"]
    assert body["user"]["roles"] == ["admin"]
    assert client.cookies.get("opencare_refresh")
    assert client.cookies.get("opencare_csrf") == body["csrf_token"]


async def test_login_rejects_wrong_password(client) -> None:
    response = await login(client, password="WrongPassword-2026!")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "auth.invalid_credentials"
    assert "opencare_refresh" not in client.cookies


async def test_login_rejects_unknown_structure(client) -> None:
    response = await login(client, structure_code="NONESISTE")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "auth.structure_unknown"
    assert "opencare_refresh" not in client.cookies


async def test_login_requires_structure_code(client) -> None:
    response = await client.post(
        f"{API}/auth/login", json={"username": ADMIN_USERNAME, "password": ADMIN_PASSWORD}
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "request.invalid"


async def test_login_rejects_unknown_user_without_leaking(client) -> None:
    response = await login(client, username="nessuno")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "auth.invalid_credentials"


async def test_authentication_is_required(client) -> None:
    response = await client.get(f"{API}/auth/me")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "auth.missing_token"


async def test_me_returns_effective_permissions(client) -> None:
    body = (await login(client)).json()
    client.headers["Authorization"] = f"Bearer {body['access_token']}"
    response = await client.get(f"{API}/auth/me")
    assert response.status_code == 200
    assert response.json()["permissions"] == sorted(body["user"]["permissions"])


async def test_refresh_rotates_the_token(client) -> None:
    await login(client)
    old_refresh = client.cookies.get("opencare_refresh")
    csrf = _csrf(client)
    response = await client.post(f"{API}/auth/refresh", headers={"X-CSRF-Token": csrf})
    assert response.status_code == 200, response.text
    new_refresh = client.cookies.get("opencare_refresh")
    assert new_refresh and new_refresh != old_refresh
    assert response.json()["access_token"]


async def test_refresh_requires_csrf_header(client) -> None:
    await login(client)
    response = await client.post(f"{API}/auth/refresh")
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "auth.csrf_invalid"


async def test_rotated_token_reuse_revokes_the_whole_family(client, app) -> None:
    await login(client)
    old_refresh = client.cookies.get("opencare_refresh")
    csrf_old = _csrf(client)
    assert (
        await client.post(f"{API}/auth/refresh", headers={"X-CSRF-Token": csrf_old})
    ).status_code == 200

    new_refresh = client.cookies.get("opencare_refresh")
    csrf_new = _csrf(client)
    assert new_refresh and new_refresh != old_refresh

    # Un attaccante in possesso del token già ruotato lo ripresenta.
    async with make_client(app) as attacker:
        attacker.cookies.set("opencare_refresh", old_refresh, path="/api/v1/auth")
        attacker.cookies.set("opencare_csrf", csrf_new, path="/")
        reuse = await attacker.post(
            f"{API}/auth/refresh", headers={"X-CSRF-Token": csrf_new}
        )
    assert reuse.status_code == 401
    assert reuse.json()["error"]["code"] == "auth.refresh_reused"

    # Il rilevamento revoca l'intera famiglia: anche il token più recente è morto.
    async with make_client(app) as victim:
        victim.cookies.set("opencare_refresh", new_refresh, path="/api/v1/auth")
        victim.cookies.set("opencare_csrf", csrf_new, path="/")
        after = await victim.post(
            f"{API}/auth/refresh", headers={"X-CSRF-Token": csrf_new}
        )
    assert after.status_code == 401
    assert after.json()["error"]["code"] in {"auth.refresh_reused", "auth.session_revoked"}


async def test_logout_revokes_access_token_and_clears_cookies(client) -> None:
    body = (await login(client)).json()
    client.headers["Authorization"] = f"Bearer {body['access_token']}"
    response = await client.post(f"{API}/auth/logout")
    assert response.status_code == 204
    assert "opencare_refresh" not in client.cookies

    me = await client.get(f"{API}/auth/me")
    assert me.status_code == 401
    assert me.json()["error"]["code"] == "auth.session_revoked"


async def test_expired_access_token_reports_session_expired(client, app, settings) -> None:
    await login(client)
    async with app.state.db.session() as session:
        user = await session.scalar(select(User).where(User.username == ADMIN_USERNAME))
        sessions = await SessionRepository(session).list_active(
            user.id, datetime.now(UTC).replace(tzinfo=None)
        )
        session_id = sessions[0].id
        key = KeyRing.from_base64(settings.master_key.get_secret_value()).derive(
            "access-token"
        )
        token, _ = create_access_token(
            key=key,
            subject=user.id,
            session_id=session_id,
            roles=["admin"],
            permissions=[],
            ttl_minutes=5,
            now=datetime.now(UTC) - timedelta(hours=1),
        )
    response = await client.get(
        f"{API}/auth/me", headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "auth.session_expired"


async def test_password_change_revokes_other_sessions(client) -> None:
    first = (await login(client)).json()
    first_token = first["access_token"]
    second = (await login(client)).json()
    second_token = second["access_token"]

    response = await client.post(
        f"{API}/auth/password/change",
        json={
            "current_password": ADMIN_PASSWORD,
            "new_password": "NuovaPassword-2027!",
        },
        headers={"Authorization": f"Bearer {second_token}"},
    )
    assert response.status_code == 204, response.text

    old_login = await login(client, password=ADMIN_PASSWORD)
    assert old_login.status_code == 401

    old_token_check = await client.get(
        f"{API}/auth/me", headers={"Authorization": f"Bearer {first_token}"}
    )
    assert old_token_check.status_code == 401
    assert old_token_check.json()["error"]["code"] == "auth.session_revoked"

    new_login = await login(client, password="NuovaPassword-2027!")
    assert new_login.status_code == 200
    assert new_login.json()["user"]["must_change_password"] is False


async def test_password_change_requires_current_password(client) -> None:
    body = (await login(client)).json()
    response = await client.post(
        f"{API}/auth/password/change",
        json={"current_password": "sbagliata", "new_password": "NuovaPassword-2027!"},
        headers={"Authorization": f"Bearer {body['access_token']}"},
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "auth.current_password_invalid"


async def test_origin_header_is_enforced_on_mutations(client) -> None:
    response = await client.post(
        f"{API}/auth/login",
        json={
            "structure_code": ADMIN_STRUCTURE_CODE,
            "username": ADMIN_USERNAME,
            "password": ADMIN_PASSWORD,
        },
        headers={"Origin": "http://evil.example"},
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "auth.origin_forbidden"

    allowed = await client.post(
        f"{API}/auth/login",
        json={
            "structure_code": ADMIN_STRUCTURE_CODE,
            "username": ADMIN_USERNAME,
            "password": ADMIN_PASSWORD,
        },
        headers={"Origin": "http://testserver"},
    )
    assert allowed.status_code == 200


async def test_health_endpoint(client) -> None:
    response = await client.get(f"{API}/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.headers["X-Request-ID"]
