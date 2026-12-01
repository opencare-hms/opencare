# SPDX-License-Identifier: AGPL-3.0-or-later
"""Query di farmacia: la giacenza non è mai memorizzata, è una somma."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Select, case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from opencare.db.models import (
    Department,
    EmergencyKit,
    EmergencyKitItem,
    KitCheck,
    Patient,
    PharmacyItem,
    PharmacyLot,
    StockMovement,
    StockThreshold,
    Supplier,
)

_INBOUND = ("RECEIPT", "RETURN", "ADJUSTMENT_INVENTORY")


def _signed_quantity():
    return case(
        (StockMovement.movement_type.in_(_INBOUND), StockMovement.quantity),
        else_=-StockMovement.quantity,
    )


class PharmacyRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def suppliers(self) -> list[Supplier]:
        return list(
            (
                await self.session.scalars(
                    select(Supplier).where(Supplier.active.is_(True)).order_by(Supplier.name)
                )
            ).all()
        )

    async def supplier(self, supplier_id: str) -> Supplier | None:
        return await self.session.get(Supplier, supplier_id)

    async def supplier_by_name(self, name: str) -> Supplier | None:
        return await self.session.scalar(select(Supplier).where(Supplier.name == name))

    async def add_supplier(self, supplier: Supplier) -> None:
        self.session.add(supplier)

    async def items(self, *, active_only: bool = False) -> list[PharmacyItem]:
        query = select(PharmacyItem).order_by(PharmacyItem.name)
        if active_only:
            query = query.where(PharmacyItem.active.is_(True))
        return list((await self.session.scalars(query)).all())

    async def item(self, item_id: str) -> PharmacyItem | None:
        return await self.session.get(PharmacyItem, item_id)

    async def item_by_code(self, code: str) -> PharmacyItem | None:
        return await self.session.scalar(
            select(PharmacyItem).where(PharmacyItem.code == code)
        )

    async def add_item(self, item: PharmacyItem) -> None:
        self.session.add(item)

    async def lots(self, item_id: str | None = None) -> list[PharmacyLot]:
        query = select(PharmacyLot).order_by(PharmacyLot.expiry_date)
        if item_id:
            query = query.where(PharmacyLot.item_id == item_id)
        return list((await self.session.scalars(query)).all())

    async def lot(self, lot_id: str) -> PharmacyLot | None:
        return await self.session.get(PharmacyLot, lot_id)

    async def lot_by_number(
        self, item_id: str, lot_number: str
    ) -> PharmacyLot | None:
        return await self.session.scalar(
            select(PharmacyLot).where(
                PharmacyLot.item_id == item_id,
                PharmacyLot.lot_number == lot_number,
            )
        )

    async def add_lot(self, lot: PharmacyLot) -> None:
        self.session.add(lot)

    async def add_movement(self, movement: StockMovement) -> None:
        self.session.add(movement)

    async def movements(
        self, *, item_id: str | None = None, limit: int = 100
    ) -> list[StockMovement]:
        query = select(StockMovement).order_by(StockMovement.occurred_at.desc()).limit(limit)
        if item_id:
            query = query.where(StockMovement.item_id == item_id)
        return list((await self.session.scalars(query)).all())

    async def lot_balance(self, lot_id: str) -> int:
        value = await self.session.scalar(
            select(func.coalesce(func.sum(_signed_quantity()), 0)).where(
                StockMovement.lot_id == lot_id,
            )
        )
        return int(value or 0)

    async def stock(self, *, item_id: str | None = None) -> list[dict]:
        signed = func.sum(_signed_quantity()).label("quantity")
        query: Select = (
            select(
                PharmacyItem.id.label("item_id"),
                PharmacyItem.code,
                PharmacyItem.name,
                PharmacyItem.unit,
                PharmacyLot.id.label("lot_id"),
                PharmacyLot.lot_number,
                PharmacyLot.expiry_date,
                signed,
            )
            .join(PharmacyItem, PharmacyItem.id == StockMovement.item_id)
            .outerjoin(PharmacyLot, PharmacyLot.id == StockMovement.lot_id)
            .group_by(
                PharmacyItem.id,
                PharmacyItem.code,
                PharmacyItem.name,
                PharmacyItem.unit,
                PharmacyLot.id,
                PharmacyLot.lot_number,
                PharmacyLot.expiry_date,
            )
            .order_by(PharmacyItem.name, PharmacyLot.expiry_date)
        )
        if item_id:
            query = query.where(StockMovement.item_id == item_id)
        rows = (await self.session.execute(query)).mappings().all()
        return [dict(row) for row in rows]

    async def department_stock(self, department_id: str) -> list[dict]:
        query = (
            select(
                PharmacyItem.id.label("item_id"),
                PharmacyItem.code,
                PharmacyItem.name,
                PharmacyItem.unit,
                func.coalesce(func.sum(StockMovement.quantity), 0).label("quantity"),
            )
            .join(PharmacyItem, PharmacyItem.id == StockMovement.item_id)
            .where(
                StockMovement.movement_type == "ISSUE_DEPARTMENT",
                StockMovement.to_department_id == department_id,
            )
            .group_by(PharmacyItem.id, PharmacyItem.code, PharmacyItem.name, PharmacyItem.unit)
            .order_by(PharmacyItem.name)
        )
        rows = (await self.session.execute(query)).mappings().all()
        return [dict(row) for row in rows]

    async def item_balance(self, item_id: str) -> int:
        value = await self.session.scalar(
            select(func.coalesce(func.sum(_signed_quantity()), 0)).where(
                StockMovement.item_id == item_id,
            )
        )
        return int(value or 0)

    async def expiring_lots(self, until: date) -> list[dict]:
        query = (
            select(
                PharmacyLot.id,
                PharmacyLot.lot_number,
                PharmacyLot.expiry_date,
                PharmacyItem.code,
                PharmacyItem.name,
            )
            .join(PharmacyItem, PharmacyItem.id == PharmacyLot.item_id)
            .where(
                PharmacyLot.status == "ACTIVE",
                PharmacyLot.expiry_date <= until,
            )
            .order_by(PharmacyLot.expiry_date)
        )
        rows = (await self.session.execute(query)).mappings().all()
        return [dict(row) for row in rows]

    async def thresholds(self) -> list[StockThreshold]:
        return list((await self.session.scalars(select(StockThreshold))).all())

    async def threshold(
        self, item_id: str, department_id: str | None
    ) -> StockThreshold | None:
        query = select(StockThreshold).where(StockThreshold.item_id == item_id)
        if department_id is None:
            query = query.where(StockThreshold.department_id.is_(None))
        else:
            query = query.where(StockThreshold.department_id == department_id)
        return await self.session.scalar(query)

    async def add_threshold(self, threshold: StockThreshold) -> None:
        self.session.add(threshold)

    async def department(self, department_id: str) -> Department | None:
        return await self.session.get(Department, department_id)

    async def patient(self, patient_id: str) -> Patient | None:
        return await self.session.get(Patient, patient_id)

    async def kits(self) -> list[EmergencyKit]:
        return list(
            (
                await self.session.scalars(
                    select(EmergencyKit).order_by(EmergencyKit.name)
                )
            ).all()
        )

    async def kit(self, kit_id: str) -> EmergencyKit | None:
        return await self.session.get(EmergencyKit, kit_id)

    async def kit_by_code(self, code: str) -> EmergencyKit | None:
        return await self.session.scalar(
            select(EmergencyKit).where(EmergencyKit.code == code)
        )

    async def add_kit(self, kit: EmergencyKit) -> None:
        self.session.add(kit)

    async def kit_items(self, kit_id: str) -> list[dict]:
        query = (
            select(
                EmergencyKitItem.id,
                EmergencyKitItem.required_quantity,
                PharmacyItem.id.label("item_id"),
                PharmacyItem.code,
                PharmacyItem.name,
                PharmacyItem.unit,
            )
            .join(PharmacyItem, PharmacyItem.id == EmergencyKitItem.item_id)
            .where(EmergencyKitItem.kit_id == kit_id)
            .order_by(PharmacyItem.name)
        )
        rows = (await self.session.execute(query)).mappings().all()
        return [dict(row) for row in rows]

    async def kit_item(
        self, kit_id: str, item_id: str
    ) -> EmergencyKitItem | None:
        return await self.session.scalar(
            select(EmergencyKitItem).where(
                EmergencyKitItem.kit_id == kit_id,
                EmergencyKitItem.item_id == item_id,
            )
        )

    async def add_kit_item(self, item: EmergencyKitItem) -> None:
        self.session.add(item)

    async def checks(self, kit_id: str, limit: int = 10) -> list[KitCheck]:
        return list(
            (
                await self.session.scalars(
                    select(KitCheck)
                    .where(KitCheck.kit_id == kit_id)
                    .order_by(KitCheck.checked_at.desc())
                    .limit(limit)
                )
            ).all()
        )

    async def latest_check(self, kit_id: str) -> KitCheck | None:
        return await self.session.scalar(
            select(KitCheck)
            .where(KitCheck.kit_id == kit_id)
            .order_by(KitCheck.checked_at.desc())
            .limit(1)
        )

    async def add_check(self, check: KitCheck) -> None:
        self.session.add(check)

    async def consumption(
        self, *, start: datetime, end: datetime, department_id: str | None
    ) -> list[dict]:
        query = (
            select(
                StockMovement.to_department_id,
                PharmacyItem.code,
                PharmacyItem.name,
                PharmacyItem.unit,
                func.sum(StockMovement.quantity).label("quantity"),
            )
            .join(PharmacyItem, PharmacyItem.id == StockMovement.item_id)
            .where(
                StockMovement.movement_type.in_(
                    ("ISSUE_DEPARTMENT", "ISSUE_PATIENT", "ISSUE_ER")
                ),
                StockMovement.occurred_at >= start,
                StockMovement.occurred_at <= end,
            )
            .group_by(
                StockMovement.to_department_id,
                PharmacyItem.code,
                PharmacyItem.name,
                PharmacyItem.unit,
            )
            .order_by(PharmacyItem.name)
        )
        if department_id:
            query = query.where(StockMovement.to_department_id == department_id)
        rows = (await self.session.execute(query)).mappings().all()
        return [dict(row) for row in rows]

    async def total_value(self) -> Decimal:
        balances = (
            select(
                StockMovement.lot_id.label("lot_id"),
                func.sum(_signed_quantity()).label("quantity"),
            )
            .where(StockMovement.lot_id.is_not(None))
            .group_by(StockMovement.lot_id)
            .subquery()
        )
        query = select(
            func.coalesce(
                func.sum(
                    balances.c.quantity * func.coalesce(PharmacyLot.unit_cost, 0)
                ),
                0,
            )
        ).select_from(balances).join(PharmacyLot, PharmacyLot.id == balances.c.lot_id)
        value = await self.session.scalar(query)
        return Decimal(str(value or 0))
