# SPDX-License-Identifier: AGPL-3.0-or-later
"""RBAC granulare e amministrazione utenti."""

from __future__ import annotations

from opencare.domain.rbac import PERMISSION_CODES
from tests.support import ADMIN_USERNAME, API, USER_PASSWORD, login, make_client


async def test_admin_can_list_and_read_users(admin_client) -> None:
    response = await admin_client.get(f"{API}/admin/users")
    assert response.status_code == 200
    assert any(user["username"] == ADMIN_USERNAME for user in response.json()["items"])


async def test_role_catalog_is_exposed(admin_client) -> None:
    roles = await admin_client.get(f"{API}/admin/roles")
    assert roles.status_code == 200
    assert len(roles.json()) == 14
    auditor = next(role for role in roles.json() if role["code"] == "readonly_auditor")
    assert "admin.audit.read" in auditor["permissions"]
    assert "admin.users.write" not in auditor["permissions"]

    permissions = await admin_client.get(f"{API}/admin/permissions")
    assert permissions.status_code == 200
    assert len(permissions.json()) == len(PERMISSION_CODES)


async def test_forbidden_without_permission(client, app, user_factory) -> None:
    await user_factory("auditor1", ["readonly_auditor"])
    async with make_client(app) as auditor:
        authenticated = await login(
            auditor, username="auditor1", password=USER_PASSWORD
        )
        assert authenticated.status_code == 200
        allowed = await auditor.get(f"{API}/admin/audit-log")
        assert allowed.status_code == 200

        denied = await auditor.get(f"{API}/admin/users")
        assert denied.status_code == 403
        error = denied.json()["error"]
        assert error["code"] == "auth.forbidden"
        assert error["params"]["permission"] == "admin.users.write"


async def test_auditor_cannot_create_users(client, app, user_factory) -> None:
    await user_factory("auditor2", ["readonly_auditor"])
    async with make_client(app) as auditor:
        await login(auditor, username="auditor2", password=USER_PASSWORD)
        response = await auditor.post(
            f"{API}/admin/users",
            json={
                "username": "nuovo.utente",
                "full_name": "Nuovo Utente",
                "professional_role": "MEDICO",
                "role_codes": ["er_doctor"],
            },
        )
        assert response.status_code == 403


async def test_admin_creates_user_with_temporary_password(admin_client) -> None:
    response = await admin_client.post(
        f"{API}/admin/users",
        json={
            "username": "Mario.Rossi",
            "full_name": "Mario Rossi",
            "professional_role": "medico",
            "role_codes": ["er_doctor"],
            "email": "mario.rossi@example.it",
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["user"]["username"] == "mario.rossi"
    assert body["user"]["professional_role"] == "MEDICO"
    assert body["user"]["roles"] == ["er_doctor"]
    assert body["user"]["must_change_password"] is True
    assert len(body["temporary_password"]) >= 12


async def test_duplicate_username_is_rejected(admin_client) -> None:
    payload = {
        "username": ADMIN_USERNAME,
        "full_name": "Duplicato",
        "professional_role": "MEDICO",
    }
    response = await admin_client.post(f"{API}/admin/users", json=payload)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "admin.username_taken"


async def test_unknown_role_is_rejected(admin_client) -> None:
    response = await admin_client.post(
        f"{API}/admin/users",
        json={
            "username": "ruolo.errato",
            "full_name": "Ruolo Errato",
            "professional_role": "MEDICO",
            "role_codes": ["inesistente"],
        },
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "admin.role_unknown"


async def test_deactivated_user_cannot_login(admin_client, app) -> None:
    created = await admin_client.post(
        f"{API}/admin/users",
        json={
            "username": "disattivato",
            "full_name": "Utente Disattivato",
            "professional_role": "INFERMIERE",
            "password": USER_PASSWORD,
            "role_codes": ["ward_nurse"],
        },
    )
    assert created.status_code == 201
    user_id = created.json()["user"]["id"]

    updated = await admin_client.patch(
        f"{API}/admin/users/{user_id}", json={"active": False}
    )
    assert updated.status_code == 200
    assert updated.json()["active"] is False

    async with make_client(app) as other:
        response = await login(other, username="disattivato", password=USER_PASSWORD)
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "auth.account_disabled"


async def test_last_admin_cannot_be_deactivated(admin_client) -> None:
    users = (await admin_client.get(f"{API}/admin/users")).json()["items"]
    admin = next(user for user in users if user["username"] == ADMIN_USERNAME)
    response = await admin_client.patch(
        f"{API}/admin/users/{admin['id']}", json={"active": False}
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "admin.last_admin"

    roles = await admin_client.put(
        f"{API}/admin/users/{admin['id']}/roles", json={"role_codes": ["readonly_auditor"]}
    )
    assert roles.status_code == 409
    assert roles.json()["error"]["code"] == "admin.last_admin"


async def test_password_reset_revokes_sessions_and_returns_temporary(admin_client, app) -> None:
    created = await admin_client.post(
        f"{API}/admin/users",
        json={
            "username": "reset.me",
            "full_name": "Reset Password",
            "professional_role": "INFERMIERE",
            "password": USER_PASSWORD,
            "role_codes": ["ward_nurse"],
        },
    )
    user_id = created.json()["user"]["id"]

    async with make_client(app) as user_client:
        first_login = await login(
            user_client, username="reset.me", password=USER_PASSWORD
        )
        assert first_login.status_code == 200
        token = user_client.headers.get("Authorization")

    response = await admin_client.post(f"{API}/admin/users/{user_id}/reset-password")
    assert response.status_code == 200
    temporary = response.json()["temporary_password"]
    assert temporary != USER_PASSWORD

    async with make_client(app) as user_client:
        user_client.headers["Authorization"] = token
        me = await user_client.get(f"{API}/auth/me")
        assert me.status_code == 401

        wrong = await login(
            user_client, username="reset.me", password=USER_PASSWORD
        )
        assert wrong.status_code == 401
        correct = await login(
            user_client, username="reset.me", password=temporary
        )
        assert correct.status_code == 200
