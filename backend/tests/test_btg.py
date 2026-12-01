# SPDX-License-Identifier: AGPL-3.0-or-later
"""Break-the-glass: motivazione obbligatoria, durata, revoca, audit."""

from __future__ import annotations

from opencare.core.ids import new_ulid
from opencare.core.timeutil import utcnow
from opencare.services.btg import BreakGlassService
from tests.support import API, USER_PASSWORD, login, make_client

VALID_REASON = "Paziente incosciente, necessaria consultazione della cartella pregressa."


async def test_short_reason_is_rejected(admin_client) -> None:
    response = await admin_client.post(
        f"{API}/auth/break-glass",
        json={"patient_id": new_ulid(), "reason": "troppo corto"},
    )
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "security.btg_reason_too_short"
    assert error["params"]["min_length"] == 30


async def test_duration_and_scope_are_validated(admin_client) -> None:
    patient_id = new_ulid()
    too_long = await admin_client.post(
        f"{API}/auth/break-glass",
        json={"patient_id": patient_id, "reason": VALID_REASON, "duration_minutes": 61},
    )
    assert too_long.status_code == 422
    assert too_long.json()["error"]["code"] == "security.btg_duration_invalid"

    bad_scope = await admin_client.post(
        f"{API}/auth/break-glass",
        json={"patient_id": patient_id, "reason": VALID_REASON, "scope": "tutto"},
    )
    assert bad_scope.status_code == 422
    assert bad_scope.json()["error"]["code"] == "security.btg_scope_invalid"

    invalid_id = await admin_client.post(
        f"{API}/auth/break-glass",
        json={"patient_id": "non-un-ulid", "reason": VALID_REASON},
    )
    assert invalid_id.status_code == 422
    assert invalid_id.json()["error"]["code"] == "security.invalid_patient_id"


async def test_grant_is_created_listed_and_revoked(admin_client, app) -> None:
    patient_id = new_ulid()
    created = await admin_client.post(
        f"{API}/auth/break-glass",
        json={"patient_id": patient_id, "reason": VALID_REASON, "duration_minutes": 15},
    )
    assert created.status_code == 201, created.text
    grant = created.json()
    assert grant["active"] is True
    assert grant["scope"] == "patient"
    assert grant["patient_id"] == patient_id

    listing = await admin_client.get(
        f"{API}/admin/security/btg", params={"active": True}
    )
    assert listing.status_code == 200
    listed = [item for item in listing.json()["items"] if item["id"] == grant["id"]]
    assert listed and listed[0]["username"] == "admin"
    assert listed[0]["reason"] == VALID_REASON

    async with app.state.db.session() as session:
        service = BreakGlassService(session, app.state.settings)
        assert await service.has_active_grant(
            user_id=grant["user_id"], patient_id=patient_id
        )

    revoked = await admin_client.delete(f"{API}/auth/break-glass/{grant['id']}")
    assert revoked.status_code == 200
    assert revoked.json()["active"] is False

    async with app.state.db.session() as session:
        service = BreakGlassService(session, app.state.settings)
        assert not await service.has_active_grant(
            user_id=grant["user_id"], patient_id=patient_id
        )


async def test_expired_grant_is_not_active(app, admin_client) -> None:
    patient_id = new_ulid()
    created = await admin_client.post(
        f"{API}/auth/break-glass",
        json={"patient_id": patient_id, "reason": VALID_REASON, "duration_minutes": 1},
    )
    grant_id = created.json()["id"]
    async with app.state.db.session() as session:
        service = BreakGlassService(session, app.state.settings)
        grant = await service.repo.get(grant_id)
        grant.expires_at = utcnow().replace(year=2020)
        await session.commit()
    async with app.state.db.session() as session:
        service = BreakGlassService(session, app.state.settings)
        assert not await service.has_active_grant(
            user_id=created.json()["user_id"], patient_id=patient_id
        )


async def test_grant_without_permission_is_forbidden(app, user_factory) -> None:
    await user_factory("auditor_btg", ["readonly_auditor"])
    async with make_client(app) as nurse:
        await login(nurse, username="auditor_btg", password=USER_PASSWORD)
        response = await nurse.post(
            f"{API}/auth/break-glass",
            json={"patient_id": new_ulid(), "reason": VALID_REASON},
        )
        assert response.status_code == 403


async def test_break_glass_events_are_audited(admin_client) -> None:
    patient_id = new_ulid()
    created = await admin_client.post(
        f"{API}/auth/break-glass",
        json={"patient_id": patient_id, "reason": VALID_REASON},
    )
    assert created.status_code == 201

    entries = await admin_client.get(
        f"{API}/admin/audit-log",
        params={"action": "security.btg.granted", "patient_id": patient_id},
    )
    assert entries.status_code == 200
    items = entries.json()["items"]
    assert len(items) == 1
    assert items[0]["break_glass_grant_id"] == created.json()["id"]
    assert items[0]["reason"] == VALID_REASON
    assert items[0]["patient_id"] == patient_id
