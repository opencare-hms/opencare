# SPDX-License-Identifier: AGPL-3.0-or-later
"""Audit log: catena di hash, immutabilità, rilevamento manomissioni."""

from __future__ import annotations

import pytest
from sqlalchemy import text

from tests.support import ADMIN_PASSWORD, API, login


async def test_verify_reports_intact_chain(admin_client) -> None:
    response = await admin_client.get(f"{API}/admin/audit/verify")
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    assert body["checked"] >= 1
    assert body["head_matches"] is True


async def test_failed_login_is_audited(admin_client, client) -> None:
    await login(client, password="WrongPassword-2026!")
    response = await admin_client.get(
        f"{API}/admin/audit-log", params={"action": "auth.login.failed"}
    )
    assert response.status_code == 200
    items = response.json()["items"]
    assert items
    assert items[0]["entity"] == "user"
    assert items[0]["reason"] == "invalid_password"


async def test_chain_is_linked_and_filters_work(admin_client) -> None:
    body = (await login(admin_client, password=ADMIN_PASSWORD)).json()
    assert body["access_token"]

    entries = (await admin_client.get(f"{API}/admin/audit-log", params={"limit": 200})).json()
    assert entries["has_more"] is False
    items = entries["items"]
    assert len(items) >= 2
    for newer, older in zip(items, items[1:], strict=False):
        assert newer["prev_hash"] == older["hash"]
        assert newer["hash"] != newer["prev_hash"]


async def test_audit_log_cannot_be_updated_or_deleted(app, admin_client) -> None:
    async with app.state.db.session() as session:
        with pytest.raises(Exception) as update_error:
            await session.execute(text("UPDATE audit_log SET reason = 'tampered'"))
        assert "append-only" in str(update_error.value)
        await session.rollback()

    async with app.state.db.session() as session:
        with pytest.raises(Exception) as delete_error:
            await session.execute(text("DELETE FROM audit_log"))
        assert "append-only" in str(delete_error.value)
        await session.rollback()


async def test_tampering_is_detected_by_verification(app, admin_client) -> None:
    before = await admin_client.get(f"{API}/admin/audit/verify")
    assert before.json()["ok"] is True

    async with app.state.db.session() as session:
        entry_id = await session.scalar(
            text("SELECT id FROM audit_log ORDER BY rowid LIMIT 1")
        )
        assert entry_id
        await session.execute(text("DROP TRIGGER audit_log_no_update"))
        await session.execute(
            text("UPDATE audit_log SET reason = 'manomissione' WHERE id = :id"),
            {"id": entry_id},
        )
        await session.commit()

    after = await admin_client.get(f"{API}/admin/audit/verify")
    assert after.status_code == 200
    body = after.json()
    assert body["ok"] is False
    assert body["first_break_id"] == entry_id
    assert body["reason"] in {"hash_mismatch", "prev_hash_mismatch"}


async def test_audit_cursor_pagination(admin_client) -> None:
    for _ in range(3):
        await login(admin_client, password="WrongPassword-2026!")
    first_page = (
        await admin_client.get(f"{API}/admin/audit-log", params={"limit": 2})
    ).json()
    assert first_page["has_more"] is True
    cursor = first_page["next_cursor"]
    assert cursor
    second_page = (
        await admin_client.get(
            f"{API}/admin/audit-log", params={"limit": 2, "cursor": cursor}
        )
    ).json()
    ids_first = {item["id"] for item in first_page["items"]}
    ids_second = {item["id"] for item in second_page["items"]}
    assert ids_first.isdisjoint(ids_second)
