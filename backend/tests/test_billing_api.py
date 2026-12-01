# SPDX-License-Identifier: AGPL-3.0-or-later
"""Fatturazione e cassa: conto, ticket, pagamenti, fattura, ricevuta, sessione."""

from __future__ import annotations

from typing import Any
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from tests.support import API


async def create_patient(client: httpx.AsyncClient) -> dict[str, Any]:
    response = await client.post(
        f"{API}/patients",
        json={
            "last_name": f"Cassa {uuid4().hex[:6]}",
            "first_name": "Marta",
            "birth_date": "1979-09-12",
            "sex": "F",
            "birth_place": "Ragusa",
            "fiscal_code": None,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def test_billing_charge_payment_invoice_and_cash(
    admin_client: httpx.AsyncClient, app
) -> None:
    price_list = await admin_client.post(
        f"{API}/billing/price-lists",
        json={"code": f"PRIV{uuid4().hex[:3].upper()}", "name": "Privati"},
    )
    assert price_list.status_code == 201, price_list.text
    price_list_id = price_list.json()["id"]
    visit = await admin_client.post(
        f"{API}/billing/price-lists/{price_list_id}/items",
        json={"code": "VISITA", "description_key": "Visita specialistica", "amount": 50},
    )
    assert visit.status_code == 201, visit.text
    ticket_price = await admin_client.post(
        f"{API}/billing/price-lists/{price_list_id}/items",
        json={"code": "TICKET_PS", "description_key": "Ticket PS", "amount": 25, "kind": "TICKET"},
    )
    assert ticket_price.status_code == 201, ticket_price.text

    exemption = await admin_client.post(
        f"{API}/exemptions",
        json={"code": "E01", "description_key": "Esenzione per patologia"},
    )
    assert exemption.status_code == 201, exemption.text

    patient = await create_patient(admin_client)
    assigned = await admin_client.post(
        f"{API}/billing/patients/{patient['id']}/exemptions",
        json={"exemption_code_id": exemption.json()["id"]},
    )
    assert assigned.status_code == 201, assigned.text

    charge = await admin_client.post(
        f"{API}/billing/charges",
        json={"patient_id": patient["id"], "price_list_id": price_list_id},
    )
    assert charge.status_code == 201, charge.text
    charge_id = charge.json()["charge"]["id"]
    with_item = await admin_client.post(
        f"{API}/billing/charges/{charge_id}/items",
        json={"price_item_id": visit.json()["id"], "quantity": 2},
    )
    assert with_item.status_code == 200, with_item.text
    assert with_item.json()["charge"]["total_amount"] == 100.0

    ticket = await admin_client.post(
        f"{API}/billing/charges/{charge_id}/ticket",
        json={"price_item_id": ticket_price.json()["id"]},
    )
    assert ticket.status_code == 200, ticket.text
    ticket_item = ticket.json()["items"][-1]
    assert ticket_item["ticket_exempt"] is True
    assert ticket_item["amount"] == 0.0

    no_cash = await admin_client.post(
        f"{API}/billing/charges/{charge_id}/payments",
        json={"method": "CASH", "amount": 60},
    )
    assert no_cash.status_code == 409
    assert no_cash.json()["error"]["code"] == "billing.cash_session_required"

    cash = await admin_client.post(
        f"{API}/billing/cash-sessions", json={"opening_float": 100}
    )
    assert cash.status_code == 201, cash.text
    cash_id = cash.json()["id"]

    first = await admin_client.post(
        f"{API}/billing/charges/{charge_id}/payments",
        json={"method": "CASH", "amount": 60},
    )
    assert first.status_code == 200, first.text
    assert first.json()["charge"]["paid_amount"] == 60.0
    first_payment_id = first.json()["payments"][0]["id"]

    too_much = await admin_client.post(
        f"{API}/billing/charges/{charge_id}/payments",
        json={"method": "CARD", "amount": 50},
    )
    assert too_much.status_code == 409
    second = await admin_client.post(
        f"{API}/billing/charges/{charge_id}/payments",
        json={"method": "CARD", "amount": 40},
    )
    assert second.status_code == 200, second.text
    refund = await admin_client.post(
        f"{API}/billing/charges/{charge_id}/payments",
        json={"method": "REFUND", "amount": -20, "notes": "Storno parziale concordato"},
    )
    assert refund.status_code == 200, refund.text
    assert refund.json()["charge"]["balance"] == 20.0
    settled = await admin_client.post(
        f"{API}/billing/charges/{charge_id}/payments",
        json={"method": "CARD", "amount": 20},
    )
    assert settled.status_code == 200
    assert settled.json()["charge"]["balance"] == 0.0

    closed = await admin_client.post(f"{API}/billing/charges/{charge_id}/close")
    assert closed.status_code == 200, closed.text
    assert closed.json()["charge"]["status"] == "CLOSED"

    invoice = await admin_client.post(
        f"{API}/billing/invoices",
        json={
            "charge_id": charge_id,
            "fiscal_data": {"ragione_sociale": "Studio Medico Srl", "piva": "01234567890"},
        },
    )
    assert invoice.status_code == 201, invoice.text
    assert invoice.json()["number"].startswith("FATT-")
    pdf = await admin_client.get(f"{API}/billing/invoices/{invoice.json()['id']}/pdf")
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF-1.4")

    receipt = await admin_client.get(f"{API}/billing/receipts/{first_payment_id}/pdf")
    assert receipt.status_code == 200
    assert receipt.content.startswith(b"%PDF-1.4")
    assert receipt.headers["x-receipt-number"].startswith("RCP-")

    session_closed = await admin_client.post(
        f"{API}/billing/cash-sessions/{cash_id}/close", json={"counted_total": 160}
    )
    assert session_closed.status_code == 200, session_closed.text
    assert session_closed.json()["status"] == "CLOSED"
    assert session_closed.json()["difference"] == 0.0
    reopen = await admin_client.post(
        f"{API}/billing/cash-sessions/{cash_id}/close", json={"counted_total": 160}
    )
    assert reopen.status_code == 409

    other = await create_patient(admin_client)
    other_charge = await admin_client.post(
        f"{API}/billing/charges",
        json={"patient_id": other["id"], "price_list_id": price_list_id},
    )
    other_ticket = await admin_client.post(
        f"{API}/billing/charges/{other_charge.json()['charge']['id']}/ticket",
        json={"price_item_id": ticket_price.json()["id"]},
    )
    assert other_ticket.status_code == 200
    assert other_ticket.json()["items"][0]["ticket_exempt"] is False
    assert other_ticket.json()["items"][0]["amount"] == 25.0

    async with app.state.db.session() as session:
        with pytest.raises(IntegrityError):
            await session.execute(
                text("UPDATE payments SET amount = 1 WHERE id = :id"),
                {"id": first_payment_id},
            )
            await session.commit()
