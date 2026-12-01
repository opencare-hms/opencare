# SPDX-License-Identifier: AGPL-3.0-or-later
"""Casi d'uso di fatturazione, cassa, esenzioni e convenzioni.

Regole: i pagamenti sono append-only (trigger), il saldo è sempre calcolato,
il ticket PS azzera l'importo quando esiste un'esenzione valida alla data,
una sessione di cassa chiusa non si riapre.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from opencare.core.config import Settings
from opencare.core.errors import AppError
from opencare.core.ids import new_ulid
from opencare.core.pdf import SimplePdfRenderer
from opencare.core.timeutil import utcnow
from opencare.db.models import (
    CashSession,
    Charge,
    ChargeItem,
    ExemptionCode,
    InsuranceAgreement,
    Invoice,
    PatientExemption,
    Payment,
    PriceItem,
    PriceList,
)
from opencare.domain.actor import Actor
from opencare.repositories.billing import BillingRepository
from opencare.services.audit import AuditService

PDF_RENDERER = SimplePdfRenderer()
_CENT = Decimal("0.01")
_METHODS = ("CASH", "CARD", "POS", "TRANSFER", "REFUND")


def _money(value: Any) -> Decimal:
    return Decimal(str(value or 0)).quantize(_CENT, rounding=ROUND_HALF_UP)


def _as_date(value: Any) -> date | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value))


class BillingService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        del settings
        self.session = session
        self.repo = BillingRepository(session)
        self.audit = AuditService(session)

    # -- listini ----------------------------------------------------------
    async def price_lists(self) -> list[PriceList]:
        return await self.repo.price_lists()

    async def create_price_list(
        self, *, actor: Actor, data: Mapping[str, Any]
    ) -> PriceList:
        code = str(data.get("code") or "").strip().upper()
        if not code:
            raise AppError(422, "billing.price_list_code_required")
        if await self.repo.price_list_by_code(code) is not None:
            raise AppError(409, "billing.price_list_exists", {"code": code})
        row = PriceList(
            id=new_ulid(),
            code=code,
            name=str(data.get("name") or code),
            valid_from=_as_date(data.get("valid_from")),
            valid_to=_as_date(data.get("valid_to")),
            active=bool(data.get("active", True)),
        )
        await self.repo.add_price_list(row)
        await self.audit.record(
            action="billing.price_list_created",
            entity="price_list",
            entity_id=row.id,
            actor=actor,
            reason=code,
        )
        await self.session.commit()
        return row

    async def price_items(self, price_list_id: str) -> list[PriceItem]:
        return await self.repo.price_items(price_list_id)

    async def add_price_item(
        self, *, actor: Actor, price_list_id: str, data: Mapping[str, Any]
    ) -> PriceItem:
        price_list = await self.repo.price_list(price_list_id)
        if price_list is None:
            raise AppError(404, "billing.price_list_not_found")
        code = str(data.get("code") or "").strip().upper()
        if not code:
            raise AppError(422, "billing.price_item_code_required")
        if await self.repo.price_item_by_code(price_list.id, code) is not None:
            raise AppError(409, "billing.price_item_exists", {"code": code})
        amount = _money(data.get("amount"))
        if amount < 0:
            raise AppError(422, "billing.amount_negative")
        kind = str(data.get("kind") or "SERVICE").upper()
        if kind not in ("SERVICE", "TICKET", "DRUG", "DEVICE", "OTHER"):
            raise AppError(422, "billing.price_item_kind_invalid", {"kind": kind})
        row = PriceItem(
            id=new_ulid(),
            price_list_id=price_list.id,
            code=code,
            description_key=str(data.get("description_key") or f"price.{code.lower()}"),
            amount=amount,
            kind=kind,
            ticket_applicable=bool(data.get("ticket_applicable", False)),
        )
        await self.repo.add_price_item(row)
        await self.audit.record(
            action="billing.price_item_created",
            entity="price_item",
            entity_id=row.id,
            actor=actor,
            reason=f"{code} {amount}",
        )
        await self.session.commit()
        return row

    # -- esenzioni e convenzioni -----------------------------------------
    async def exemptions(self) -> list[ExemptionCode]:
        return await self.repo.exemption_codes()

    async def create_exemption(
        self, *, actor: Actor, data: Mapping[str, Any]
    ) -> ExemptionCode:
        code = str(data.get("code") or "").strip().upper()
        if not code:
            raise AppError(422, "billing.exemption_code_required")
        if await self.repo.exemption_code_by_code(code) is not None:
            raise AppError(409, "billing.exemption_exists", {"code": code})
        row = ExemptionCode(
            id=new_ulid(),
            code=code,
            description_key=str(data.get("description_key") or f"exemption.{code.lower()}"),
            active=bool(data.get("active", True)),
        )
        await self.repo.add_exemption_code(row)
        await self.audit.record(
            action="billing.exemption_created",
            entity="exemption_code",
            entity_id=row.id,
            actor=actor,
            reason=code,
        )
        await self.session.commit()
        return row

    async def assign_exemption(
        self, *, actor: Actor, patient_id: str, data: Mapping[str, Any]
    ) -> PatientExemption:
        patient = await self.repo.patient(patient_id)
        if patient is None:
            raise AppError(404, "patient.not_found")
        code = await self.repo.exemption_code(str(data.get("exemption_code_id") or ""))
        if code is None or not code.active:
            raise AppError(404, "billing.exemption_not_found")
        valid_from = _as_date(data.get("valid_from")) or utcnow().date()
        valid_to = _as_date(data.get("valid_to"))
        if valid_to is not None and valid_to < valid_from:
            raise AppError(422, "billing.exemption_period_invalid")
        row = PatientExemption(
            id=new_ulid(),
            patient_id=patient.id,
            exemption_code_id=code.id,
            valid_from=valid_from,
            valid_to=valid_to,
            document_id=data.get("document_id"),
            created_by=actor.user_id or "",
        )
        await self.repo.add_patient_exemption(row)
        await self.audit.record(
            action="billing.exemption_assigned",
            entity="patient_exemption",
            entity_id=row.id,
            patient_id=patient.id,
            actor=actor,
            reason=f"{code.code} dal {valid_from}",
        )
        await self.session.commit()
        return row

    async def agreements(self) -> list[InsuranceAgreement]:
        return await self.repo.agreements()

    async def create_agreement(
        self, *, actor: Actor, data: Mapping[str, Any]
    ) -> InsuranceAgreement:
        code = str(data.get("code") or "").strip().upper()
        if not code:
            raise AppError(422, "billing.agreement_code_required")
        if await self.repo.agreement_by_code(code) is not None:
            raise AppError(409, "billing.agreement_exists", {"code": code})
        discount = Decimal(str(data.get("discount_percent") or 0))
        if not (0 <= discount <= 100):
            raise AppError(422, "billing.discount_invalid")
        row = InsuranceAgreement(
            id=new_ulid(),
            code=code,
            name=str(data.get("name") or code),
            discount_percent=discount,
            valid_from=_as_date(data.get("valid_from")),
            valid_to=_as_date(data.get("valid_to")),
            active=bool(data.get("active", True)),
        )
        await self.repo.add_agreement(row)
        await self.audit.record(
            action="billing.agreement_created",
            entity="insurance_agreement",
            entity_id=row.id,
            actor=actor,
            reason=code,
        )
        await self.session.commit()
        return row

    # -- conti ------------------------------------------------------------
    async def create_charge(
        self, *, actor: Actor, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        patient = await self.repo.patient(str(data.get("patient_id") or ""))
        if patient is None:
            raise AppError(404, "patient.not_found")
        encounter_id = data.get("encounter_id")
        if encounter_id:
            encounter = await self.repo.encounter(str(encounter_id))
            if encounter is None:
                raise AppError(404, "encounter.not_found")
            if encounter.patient_id != patient.id:
                raise AppError(409, "billing.encounter_patient_mismatch")
        er_access_id = data.get("er_access_id")
        if er_access_id and await self.repo.er_access(str(er_access_id)) is None:
            raise AppError(404, "billing.er_access_not_found")
        price_list_id = data.get("price_list_id")
        if price_list_id and await self.repo.price_list(str(price_list_id)) is None:
            raise AppError(404, "billing.price_list_not_found")
        agreement_id = data.get("insurance_agreement_id")
        if agreement_id:
            agreement = await self.repo.agreement(str(agreement_id))
            if agreement is None or not agreement.active:
                raise AppError(404, "billing.agreement_not_found")
        charge = Charge(
            id=new_ulid(),
            patient_id=patient.id,
            encounter_id=str(encounter_id) if encounter_id else None,
            er_access_id=str(er_access_id) if er_access_id else None,
            price_list_id=str(price_list_id) if price_list_id else None,
            insurance_agreement_id=str(agreement_id) if agreement_id else None,
            status="OPEN",
            total_amount=Decimal("0.00"),
            paid_amount=Decimal("0.00"),
            opened_at=utcnow(),
            created_by=actor.user_id or "",
        )
        await self.repo.add_charge(charge)
        await self.session.flush()
        await self.audit.record(
            action="billing.charge_opened",
            entity="charge",
            entity_id=charge.id,
            patient_id=patient.id,
            actor=actor,
        )
        await self.session.commit()
        return await self.charge_detail(charge.id)

    async def charge_detail(self, charge_id: str) -> dict[str, Any]:
        charge = await self.repo.charge(charge_id)
        if charge is None:
            raise AppError(404, "billing.charge_not_found")
        patient = await self.repo.patient(charge.patient_id)
        items = await self.repo.charge_items(charge.id)
        payments = await self.repo.payments(charge.id)
        invoice = await self.repo.invoice_by_charge(charge.id)
        total = _money(charge.total_amount)
        paid = _money(charge.paid_amount)
        return {
            "charge": {
                "id": charge.id,
                "patient_id": charge.patient_id,
                "encounter_id": charge.encounter_id,
                "er_access_id": charge.er_access_id,
                "price_list_id": charge.price_list_id,
                "insurance_agreement_id": charge.insurance_agreement_id,
                "status": charge.status,
                "total_amount": float(total),
                "paid_amount": float(paid),
                "balance": float(_money(total - paid)),
                "opened_at": charge.opened_at,
                "closed_at": charge.closed_at,
            },
            "patient": {
                "patient_id": patient.id if patient else None,
                "chart_number": patient.chart_number if patient else None,
                "last_name": patient.last_name if patient else None,
                "first_name": patient.first_name if patient else None,
            },
            "items": [
                {
                    "id": item.id,
                    "price_item_id": item.price_item_id,
                    "description": item.description,
                    "quantity": item.quantity,
                    "unit_amount": float(item.unit_amount),
                    "amount": float(item.amount),
                    "ticket_exempt": item.ticket_exempt,
                    "exemption_code_id": item.exemption_code_id,
                }
                for item in items
            ],
            "payments": [
                {
                    "id": payment.id,
                    "method": payment.method,
                    "amount": float(payment.amount),
                    "paid_at": payment.paid_at,
                    "cash_session_id": payment.cash_session_id,
                    "receipt_number": payment.receipt_number,
                    "received_by": payment.received_by,
                    "notes": payment.notes_enc,
                }
                for payment in payments
            ],
            "invoice": {
                "id": invoice.id,
                "number": invoice.number,
                "amount": float(invoice.amount),
                "issued_at": invoice.issued_at,
                "status": invoice.status,
            }
            if invoice
            else None,
        }

    async def _apply_items_total(self, charge: Charge) -> None:
        items = await self.repo.charge_items(charge.id)
        total = sum((_money(item.amount) for item in items), Decimal("0.00"))
        charge.total_amount = _money(total)

    async def add_item(
        self, *, actor: Actor, charge_id: str, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        charge = await self.repo.charge(charge_id)
        if charge is None:
            raise AppError(404, "billing.charge_not_found")
        if charge.status != "OPEN":
            raise AppError(409, "billing.charge_not_open", {"status": charge.status})
        quantity = int(data.get("quantity") or 1)
        if quantity < 1:
            raise AppError(422, "billing.quantity_invalid")
        price_item = None
        price_item_id = data.get("price_item_id")
        if price_item_id:
            price_item = await self.repo.price_item(str(price_item_id))
            if price_item is None:
                raise AppError(404, "billing.price_item_not_found")
        unit_amount = (
            _money(data["unit_amount"])
            if data.get("unit_amount") is not None
            else _money(price_item.amount if price_item else 0)
        )
        if unit_amount < 0:
            raise AppError(422, "billing.amount_negative")
        description = str(
            data.get("description")
            or (price_item.description_key if price_item else "")
            or "Prestazione"
        )
        discount = Decimal("0")
        if charge.insurance_agreement_id:
            agreement = await self.repo.agreement(charge.insurance_agreement_id)
            if agreement is not None:
                discount = Decimal(agreement.discount_percent)
        gross = unit_amount * quantity
        amount = _money(gross * (Decimal(100) - discount) / Decimal(100))
        row = ChargeItem(
            id=new_ulid(),
            charge_id=charge.id,
            price_item_id=price_item.id if price_item else None,
            description=description[:200],
            quantity=quantity,
            unit_amount=unit_amount,
            amount=amount,
            ticket_exempt=False,
        )
        await self.repo.add_charge_item(row)
        await self.session.flush()
        await self._apply_items_total(charge)
        await self.session.flush()
        await self.audit.record(
            action="billing.charge_item_added",
            entity="charge",
            entity_id=charge.id,
            patient_id=charge.patient_id,
            actor=actor,
            reason=f"{description[:80]} x{quantity} = {amount}",
        )
        await self.session.commit()
        return await self.charge_detail(charge.id)

    async def add_ticket(
        self, *, actor: Actor, charge_id: str, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        charge = await self.repo.charge(charge_id)
        if charge is None:
            raise AppError(404, "billing.charge_not_found")
        if charge.status != "OPEN":
            raise AppError(409, "billing.charge_not_open", {"status": charge.status})
        price_item = await self.repo.price_item(str(data.get("price_item_id") or ""))
        if price_item is None or price_item.kind != "TICKET":
            raise AppError(422, "billing.ticket_price_item_required")
        exemption = None
        exemptions = await self.repo.patient_exemptions(
            charge.patient_id, on=utcnow().date()
        )
        if exemptions:
            exemption = exemptions[0]
        amount = Decimal("0.00") if exemption else _money(price_item.amount)
        row = ChargeItem(
            id=new_ulid(),
            charge_id=charge.id,
            price_item_id=price_item.id,
            description=price_item.description_key,
            quantity=1,
            unit_amount=amount,
            amount=amount,
            ticket_exempt=exemption is not None,
            exemption_code_id=exemption.exemption_code_id if exemption else None,
        )
        await self.repo.add_charge_item(row)
        await self.session.flush()
        await self._apply_items_total(charge)
        await self.session.flush()
        await self.audit.record(
            action="billing.ticket_added",
            entity="charge",
            entity_id=charge.id,
            patient_id=charge.patient_id,
            actor=actor,
            reason=f"esente={row.ticket_exempt} importo={amount}",
        )
        await self.session.commit()
        return await self.charge_detail(charge.id)

    async def add_payment(
        self, *, actor: Actor, charge_id: str, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        charge = await self.repo.charge(charge_id)
        if charge is None:
            raise AppError(404, "billing.charge_not_found")
        if charge.status != "OPEN":
            raise AppError(409, "billing.charge_not_open", {"status": charge.status})
        method = str(data.get("method") or "").upper()
        if method not in _METHODS:
            raise AppError(422, "billing.payment_method_invalid", {"method": method})
        amount = _money(data.get("amount"))
        if amount == 0:
            raise AppError(422, "billing.payment_amount_zero")
        if amount < 0 and method != "REFUND":
            raise AppError(422, "billing.refund_method_required")
        if amount > 0 and method == "REFUND":
            raise AppError(422, "billing.refund_must_be_negative")
        paid = _money(charge.paid_amount)
        balance = _money(_money(charge.total_amount) - paid)
        if amount > 0 and amount > balance:
            raise AppError(
                409,
                "billing.payment_exceeds_balance",
                {"balance": float(balance), "amount": float(amount)},
            )
        if amount < 0 and abs(amount) > paid:
            raise AppError(
                409,
                "billing.refund_exceeds_paid",
                {"paid": float(paid), "amount": float(amount)},
            )
        cash_session_id = None
        if method == "CASH":
            open_session = (
                await self.repo.open_cash_session(actor.user_id or "")
                if actor.user_id
                else None
            )
            if open_session is None:
                raise AppError(409, "billing.cash_session_required")
            cash_session_id = open_session.id
        number = await self.repo.next_number("RECEIPT", utcnow().year, "RCP")
        payment = Payment(
            id=new_ulid(),
            charge_id=charge.id,
            method=method,
            amount=amount,
            paid_at=utcnow(),
            cash_session_id=cash_session_id,
            receipt_number=f"RCP-{utcnow().year}-{number:06d}",
            received_by=actor.user_id or "",
            notes_enc=data.get("notes"),
        )
        await self.repo.add_payment(payment)
        charge.paid_amount = _money(paid + amount)
        await self.session.flush()
        await self.audit.record(
            action="billing.payment_recorded",
            entity="payment",
            entity_id=payment.id,
            patient_id=charge.patient_id,
            actor=actor,
            reason=f"{method} {amount} ricevuta={payment.receipt_number}",
        )
        await self.session.commit()
        return await self.charge_detail(charge.id)

    async def close_charge(
        self, *, actor: Actor, charge_id: str
    ) -> dict[str, Any]:
        charge = await self.repo.charge(charge_id)
        if charge is None:
            raise AppError(404, "billing.charge_not_found")
        if charge.status != "OPEN":
            raise AppError(409, "billing.charge_not_open", {"status": charge.status})
        balance = _money(_money(charge.total_amount) - _money(charge.paid_amount))
        if balance != 0:
            raise AppError(409, "billing.charge_balance_open", {"balance": float(balance)})
        charge.status = "CLOSED"
        charge.closed_at = utcnow()
        await self.session.flush()
        await self.audit.record(
            action="billing.charge_closed",
            entity="charge",
            entity_id=charge.id,
            patient_id=charge.patient_id,
            actor=actor,
            reason=f"totale={charge.total_amount}",
        )
        await self.session.commit()
        return await self.charge_detail(charge.id)

    # -- fatture e ricevute ----------------------------------------------
    async def create_invoice(
        self, *, actor: Actor, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        charge = await self.repo.charge(str(data.get("charge_id") or ""))
        if charge is None:
            raise AppError(404, "billing.charge_not_found")
        if charge.status != "CLOSED":
            raise AppError(409, "billing.charge_not_closed", {"status": charge.status})
        if await self.repo.invoice_by_charge(charge.id) is not None:
            raise AppError(409, "billing.invoice_exists")
        fiscal = data.get("fiscal_data")
        if not isinstance(fiscal, Mapping) or not fiscal:
            raise AppError(422, "billing.fiscal_data_required")
        number = await self.repo.next_number("INVOICE", utcnow().year, "FATT")
        amount = _money(data.get("amount") or charge.total_amount)
        if amount <= 0:
            raise AppError(422, "billing.invoice_amount_invalid")
        row = Invoice(
            id=new_ulid(),
            charge_id=charge.id,
            number=f"FATT-{utcnow().year}-{number:06d}",
            fiscal_data_json_enc=json.dumps(dict(fiscal), ensure_ascii=False),
            amount=amount,
            issued_at=utcnow(),
            document_id=data.get("document_id"),
            status="ISSUED",
        )
        await self.repo.add_invoice(row)
        await self.session.flush()
        await self.audit.record(
            action="billing.invoice_issued",
            entity="invoice",
            entity_id=row.id,
            patient_id=charge.patient_id,
            actor=actor,
            reason=f"numero={row.number} importo={amount}",
        )
        await self.session.commit()
        return {
            "id": row.id,
            "number": row.number,
            "charge_id": row.charge_id,
            "amount": float(row.amount),
            "issued_at": row.issued_at,
            "status": row.status,
        }

    async def invoice_pdf(self, invoice_id: str) -> bytes:
        invoice = await self.repo.invoice(invoice_id)
        if invoice is None:
            raise AppError(404, "billing.invoice_not_found")
        charge = await self.repo.charge(invoice.charge_id)
        patient = await self.repo.patient(charge.patient_id) if charge else None
        lines = [
            f"Numero: {invoice.number}",
            f"Data: {invoice.issued_at.date().isoformat()}",
            f"Paziente: {patient.last_name} {patient.first_name}"
            if patient
            else "Paziente non disponibile",
            f"Cartella: {patient.chart_number}" if patient else "",
            "",
            f"Importo: EUR {_money(invoice.amount)}",
        ]
        return PDF_RENDERER.render(
            title="Fattura", lines=lines, footer="OpenCare"
        )

    async def receipt_pdf(self, payment_id: str) -> tuple[bytes, str]:
        payment = await self.repo.payment(payment_id)
        if payment is None:
            raise AppError(404, "billing.payment_not_found")
        charge = await self.repo.charge(payment.charge_id)
        patient = await self.repo.patient(charge.patient_id) if charge else None
        lines = [
            f"Ricevuta: {payment.receipt_number or payment.id}",
            f"Data: {payment.paid_at.date().isoformat()}",
            f"Paziente: {patient.last_name} {patient.first_name}"
            if patient
            else "Paziente non disponibile",
            f"Metodo: {payment.method}",
            f"Importo: EUR {_money(payment.amount)}",
            f"Conto: {payment.charge_id}",
        ]
        data = PDF_RENDERER.render(
            title="Ricevuta di pagamento", lines=lines, footer="OpenCare"
        )
        return data, payment.receipt_number or payment.id

    # -- cassa ------------------------------------------------------------
    async def cash_sessions(self) -> list[CashSession]:
        return await self.repo.cash_sessions()

    async def open_cash_session(
        self, *, actor: Actor, data: Mapping[str, Any]
    ) -> CashSession:
        if not actor.user_id:
            raise AppError(401, "auth.required")
        if await self.repo.open_cash_session(actor.user_id) is not None:
            raise AppError(409, "billing.cash_session_already_open")
        opening = _money(data.get("opening_float"))
        if opening < 0:
            raise AppError(422, "billing.opening_float_invalid")
        row = CashSession(
            id=new_ulid(),
            cashier_id=actor.user_id,
            opened_at=utcnow(),
            opening_float=opening,
            status="OPEN",
        )
        await self.repo.add_cash_session(row)
        await self.audit.record(
            action="billing.cash_session_opened",
            entity="cash_session",
            entity_id=row.id,
            actor=actor,
            reason=f"fondo={opening}",
        )
        await self.session.commit()
        return row

    async def close_cash_session(
        self, *, actor: Actor, session_id: str, data: Mapping[str, Any]
    ) -> CashSession:
        row = await self.repo.cash_session(session_id)
        if row is None:
            raise AppError(404, "billing.cash_session_not_found")
        if row.status != "OPEN":
            raise AppError(409, "billing.cash_session_closed")
        counted = _money(data.get("counted_total"))
        if counted < 0:
            raise AppError(422, "billing.counted_total_invalid")
        expected = _money(row.opening_float + Decimal(str(
            await self.repo.cash_payments_total(row.id)
        )))
        row.counted_total = counted
        row.expected_total = expected
        row.difference = _money(counted - expected)
        row.closed_at = utcnow()
        row.status = "CLOSED"
        if data.get("notes"):
            row.notes_enc = str(data["notes"])
        await self.session.flush()
        await self.audit.record(
            action="billing.cash_session_closed",
            entity="cash_session",
            entity_id=row.id,
            actor=actor,
            reason=f"atteso={expected} contato={counted} diff={row.difference}",
        )
        await self.session.commit()
        return row


__all__ = ["BillingService"]
