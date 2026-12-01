# SPDX-License-Identifier: AGPL-3.0-or-later
"""Farmacia: lotti, movimenti append-only, giacenze, allerte, kit e consumi."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from tests.support import API


async def resolve_department(client: httpx.AsyncClient, code: str = "MED") -> str:
    board = await client.get(f"{API}/adt/board")
    assert board.status_code == 200, board.text
    return {row["code"]: row["id"] for row in board.json()}[code]


async def create_item(client: httpx.AsyncClient, code: str, **kwargs: Any) -> dict:
    response = await client.post(
        f"{API}/pharmacy/items",
        json={
            "code": code,
            "name": f"Farmaco {code}",
            "kind": "DRUG",
            "unit": "FL",
            **kwargs,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def test_pharmacy_stock_alerts_and_kits(
    admin_client: httpx.AsyncClient, app
) -> None:
    supplier = await admin_client.post(
        f"{API}/pharmacy/suppliers",
        json={"name": f"Fornitore {uuid4().hex[:6]}", "vat_number": "IT01234567890"},
    )
    assert supplier.status_code == 201, supplier.text
    duplicate = await admin_client.post(
        f"{API}/pharmacy/suppliers", json={"name": supplier.json()["name"]}
    )
    assert duplicate.status_code == 409

    item = await create_item(admin_client, "PARA")
    lot = await admin_client.post(
        f"{API}/pharmacy/lots",
        json={
            "item_id": item["id"],
            "lot_number": "L-2026-01",
            "expiry_date": (date.today() + timedelta(days=45)).isoformat(),
            "quantity": 100,
            "unit_cost": 1.25,
            "supplier_id": supplier.json()["id"],
        },
    )
    assert lot.status_code == 201, lot.text
    assert lot.json()["status"] == "ACTIVE"
    duplicate_lot = await admin_client.post(
        f"{API}/pharmacy/lots",
        json={
            "item_id": item["id"],
            "lot_number": "L-2026-01",
            "expiry_date": (date.today() + timedelta(days=90)).isoformat(),
            "quantity": 10,
        },
    )
    assert duplicate_lot.status_code == 409

    stock = await admin_client.get(f"{API}/pharmacy/stock", params={"item_id": item["id"]})
    assert stock.status_code == 200, stock.text
    assert stock.json()["rows"][0]["quantity"] == 100

    threshold = await admin_client.post(
        f"{API}/pharmacy/thresholds",
        json={"item_id": item["id"], "min_quantity": 120, "reorder_quantity": 200},
    )
    assert threshold.status_code == 200, threshold.text

    alerts = await admin_client.get(f"{API}/pharmacy/alerts")
    assert alerts.status_code == 200, alerts.text
    body = alerts.json()
    assert any(row["type"] == "LOW_STOCK" for row in body["low_stock"])
    assert any(row["type"] == "LOT_EXPIRING" for row in body["lots"])

    department_id = await resolve_department(admin_client)
    issue = await admin_client.post(
        f"{API}/pharmacy/movements",
        json={
            "item_id": item["id"],
            "lot_id": lot.json()["id"],
            "movement_type": "ISSUE_DEPARTMENT",
            "quantity": 30,
            "department_id": department_id,
        },
    )
    assert issue.status_code == 201, issue.text
    assert issue.json()["signed_quantity"] == -30
    central = await admin_client.get(
        f"{API}/pharmacy/stock", params={"item_id": item["id"]}
    )
    assert central.json()["rows"][0]["quantity"] == 70
    ward = await admin_client.get(
        f"{API}/pharmacy/stock", params={"department_id": department_id}
    )
    assert any(
        row["item_id"] == item["id"] and row["quantity"] == 30
        for row in ward.json()["rows"]
    )

    too_much = await admin_client.post(
        f"{API}/pharmacy/movements",
        json={
            "item_id": item["id"],
            "lot_id": lot.json()["id"],
            "movement_type": "ISSUE_PATIENT",
            "quantity": 500,
            "patient_id": "01HZZZZZZZZZZZZZZZZZZZZZZZ",
        },
    )
    assert too_much.status_code in (404, 409)

    consumption = await admin_client.get(
        f"{API}/pharmacy/reports/consumption",
        params={
            "start": date.today().isoformat(),
            "end": date.today().isoformat(),
            "department_id": department_id,
        },
    )
    assert consumption.status_code == 200, consumption.text
    assert consumption.json()[0]["quantity"] == 30

    kit = await admin_client.post(
        f"{API}/pharmacy/emergency-kits",
        json={
            "code": f"KIT-{uuid4().hex[:4].upper()}",
            "name": "Kit rianimazione",
            "department_id": department_id,
            "items": [{"item_id": item["id"], "required_quantity": 5}],
        },
    )
    assert kit.status_code == 201, kit.text
    kit_id = kit.json()["kit"]["id"]
    assert kit.json()["items"][0]["available_central"] == 70
    incomplete = await admin_client.post(
        f"{API}/pharmacy/emergency-kits/{kit_id}/checks",
        json={"complete": False, "discrepancies": "Mancano due fiale di adrenalina"},
    )
    assert incomplete.status_code == 200, incomplete.text
    assert incomplete.json()["kit"]["complete"] is False
    alerts_after = await admin_client.get(f"{API}/pharmacy/alerts")
    assert any(
        row["type"] == "KIT_CHECK_INCOMPLETE" for row in alerts_after.json()["kits"]
    )
    complete = await admin_client.post(
        f"{API}/pharmacy/emergency-kits/{kit_id}/checks", json={"complete": True}
    )
    assert complete.status_code == 200
    assert complete.json()["kit"]["complete"] is True

    async with app.state.db.session() as session:
        with pytest.raises(IntegrityError):
            await session.execute(
                text("UPDATE stock_movements SET quantity = 1 WHERE item_id = :id"),
                {"id": item["id"]},
            )
            await session.commit()
