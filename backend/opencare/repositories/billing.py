# SPDX-License-Identifier: AGPL-3.0-or-later
"""Query di fatturazione e cassa."""

from __future__ import annotations

from datetime import date

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from opencare.core.ids import new_ulid
from opencare.core.timeutil import utcnow
from opencare.db.models import (
    CashSession,
    Charge,
    ChargeItem,
    Encounter,
    ErAccess,
    ExemptionCode,
    InsuranceAgreement,
    Invoice,
    Patient,
    PatientExemption,
    Payment,
    PriceItem,
    PriceList,
)


class BillingRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def patient(self, patient_id: str) -> Patient | None:
        return await self.session.get(Patient, patient_id)

    async def encounter(self, encounter_id: str) -> Encounter | None:
        return await self.session.get(Encounter, encounter_id)

    async def er_access(self, er_access_id: str) -> ErAccess | None:
        return await self.session.get(ErAccess, er_access_id)

    async def price_lists(self) -> list[PriceList]:
        return list(
            (
                await self.session.scalars(
                    select(PriceList).order_by(PriceList.code)
                )
            ).all()
        )

    async def price_list(self, price_list_id: str) -> PriceList | None:
        return await self.session.get(PriceList, price_list_id)

    async def price_list_by_code(self, code: str) -> PriceList | None:
        return await self.session.scalar(
            select(PriceList).where(PriceList.code == code)
        )

    async def add_price_list(self, row: PriceList) -> None:
        self.session.add(row)

    async def price_items(self, price_list_id: str) -> list[PriceItem]:
        return list(
            (
                await self.session.scalars(
                    select(PriceItem)
                    .where(PriceItem.price_list_id == price_list_id)
                    .order_by(PriceItem.code)
                )
            ).all()
        )

    async def price_item(self, price_item_id: str) -> PriceItem | None:
        return await self.session.get(PriceItem, price_item_id)

    async def price_item_by_code(
        self, price_list_id: str, code: str
    ) -> PriceItem | None:
        return await self.session.scalar(
            select(PriceItem).where(
                PriceItem.price_list_id == price_list_id,
                PriceItem.code == code,
            )
        )

    async def add_price_item(self, row: PriceItem) -> None:
        self.session.add(row)

    async def exemption_codes(self) -> list[ExemptionCode]:
        return list(
            (
                await self.session.scalars(
                    select(ExemptionCode).order_by(ExemptionCode.code)
                )
            ).all()
        )

    async def exemption_code(self, code_id: str) -> ExemptionCode | None:
        return await self.session.get(ExemptionCode, code_id)

    async def exemption_code_by_code(self, code: str) -> ExemptionCode | None:
        return await self.session.scalar(
            select(ExemptionCode).where(ExemptionCode.code == code)
        )

    async def add_exemption_code(self, row: ExemptionCode) -> None:
        self.session.add(row)

    async def patient_exemptions(
        self, patient_id: str, *, on: date | None = None
    ) -> list[PatientExemption]:
        query = select(PatientExemption).where(PatientExemption.patient_id == patient_id)
        if on is not None:
            query = query.where(
                PatientExemption.valid_from <= on,
                (PatientExemption.valid_to.is_(None))
                | (PatientExemption.valid_to >= on),
            )
        return list((await self.session.scalars(query)).all())

    async def add_patient_exemption(self, row: PatientExemption) -> None:
        self.session.add(row)

    async def agreements(self) -> list[InsuranceAgreement]:
        return list(
            (
                await self.session.scalars(
                    select(InsuranceAgreement).order_by(InsuranceAgreement.code)
                )
            ).all()
        )

    async def agreement(self, agreement_id: str) -> InsuranceAgreement | None:
        return await self.session.get(InsuranceAgreement, agreement_id)

    async def agreement_by_code(self, code: str) -> InsuranceAgreement | None:
        return await self.session.scalar(
            select(InsuranceAgreement).where(InsuranceAgreement.code == code)
        )

    async def add_agreement(self, row: InsuranceAgreement) -> None:
        self.session.add(row)

    async def charge(self, charge_id: str) -> Charge | None:
        return await self.session.get(Charge, charge_id)

    async def open_charge_for_patient(self, patient_id: str) -> Charge | None:
        return await self.session.scalar(
            select(Charge)
            .where(Charge.patient_id == patient_id, Charge.status == "OPEN")
            .order_by(Charge.opened_at.desc())
            .limit(1)
        )

    async def add_charge(self, row: Charge) -> None:
        self.session.add(row)

    async def charge_items(self, charge_id: str) -> list[ChargeItem]:
        return list(
            (
                await self.session.scalars(
                    select(ChargeItem)
                    .where(ChargeItem.charge_id == charge_id)
                    .order_by(ChargeItem.created_at)
                )
            ).all()
        )

    async def add_charge_item(self, row: ChargeItem) -> None:
        self.session.add(row)

    async def payments(self, charge_id: str) -> list[Payment]:
        return list(
            (
                await self.session.scalars(
                    select(Payment)
                    .where(Payment.charge_id == charge_id)
                    .order_by(Payment.paid_at)
                )
            ).all()
        )

    async def payment(self, payment_id: str) -> Payment | None:
        return await self.session.get(Payment, payment_id)

    async def add_payment(self, row: Payment) -> None:
        self.session.add(row)

    async def paid_total(self, charge_id: str) -> float:
        value = await self.session.scalar(
            select(func.coalesce(func.sum(Payment.amount), 0)).where(
                Payment.charge_id == charge_id
            )
        )
        return float(value or 0)

    async def invoice_by_charge(self, charge_id: str) -> Invoice | None:
        return await self.session.scalar(
            select(Invoice).where(Invoice.charge_id == charge_id)
        )

    async def invoice(self, invoice_id: str) -> Invoice | None:
        return await self.session.get(Invoice, invoice_id)

    async def add_invoice(self, row: Invoice) -> None:
        self.session.add(row)

    async def count_invoices(self, prefix: str) -> int:
        return int(
            await self.session.scalar(
                select(func.count(Invoice.id)).where(Invoice.number.like(f"{prefix}%"))
            )
            or 0
        )

    async def cash_sessions(self) -> list[CashSession]:
        return list(
            (
                await self.session.scalars(
                    select(CashSession).order_by(CashSession.opened_at.desc())
                )
            ).all()
        )

    async def cash_session(self, session_id: str) -> CashSession | None:
        return await self.session.get(CashSession, session_id)

    async def open_cash_session(self, cashier_id: str) -> CashSession | None:
        return await self.session.scalar(
            select(CashSession).where(
                CashSession.cashier_id == cashier_id,
                CashSession.status == "OPEN",
            )
        )

    async def add_cash_session(self, row: CashSession) -> None:
        self.session.add(row)

    async def next_number(self, scope: str, year: int, prefix: str) -> int:
        await self.session.execute(
            text(
                "INSERT OR IGNORE INTO sequence_counters "
                "(id, scope, year, next_value, prefix, created_at, updated_at) "
                "VALUES (:id, :scope, :year, 1, :prefix, :now, :now)"
            ),
            {
                "id": new_ulid(),
                "scope": scope,
                "year": year,
                "prefix": prefix,
                "now": utcnow(),
            },
        )
        value = await self.session.scalar(
            text(
                "UPDATE sequence_counters SET next_value = next_value + 1 "
                "WHERE scope = :scope AND year = :year RETURNING next_value"
            ),
            {"scope": scope, "year": year},
        )
        return int(value) - 1

    async def cash_payments_total(self, session_id: str) -> float:
        value = await self.session.scalar(
            select(func.coalesce(func.sum(Payment.amount), 0)).where(
                Payment.cash_session_id == session_id
            )
        )
        return float(value or 0)
