# SPDX-License-Identifier: AGPL-3.0-or-later
"""Casi d'uso di farmacia e magazzino.

Regole chiave: movimenti append-only, giacenza calcolata, nessuna uscita che
renda negativa la giacenza di un lotto, controlli dei kit con scadenza di
richiamo quando il controllo è incompleto.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from opencare.core.config import Settings
from opencare.core.errors import AppError
from opencare.core.ids import new_ulid
from opencare.core.timeutil import naive_utc, utcnow
from opencare.db.models import (
    ComplianceDeadline,
    EmergencyKit,
    EmergencyKitItem,
    KitCheck,
    PharmacyItem,
    PharmacyLot,
    StockMovement,
    StockThreshold,
    Supplier,
)
from opencare.domain import enums
from opencare.domain.actor import Actor
from opencare.repositories.pharmacy import PharmacyRepository
from opencare.services.audit import AuditService

_OUTBOUND = {
    "ISSUE_DEPARTMENT": "to_department_id",
    "ISSUE_PATIENT": "to_patient_id",
    "ISSUE_ER": "er_access_id",
}
_EXPIRY_ALERT_DAYS = 90


def _decimal(value: Any) -> Decimal | None:
    if value is None or value == "":
        return None
    return Decimal(str(value))


class PharmacyService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        del settings
        self.session = session
        self.repo = PharmacyRepository(session)
        self.audit = AuditService(session)

    # -- anagrafiche ------------------------------------------------------
    async def list_suppliers(self) -> list[Supplier]:
        return await self.repo.suppliers()

    async def create_supplier(
        self, *, actor: Actor, data: Mapping[str, Any]
    ) -> Supplier:
        name = str(data.get("name") or "").strip()
        if len(name) < 2:
            raise AppError(422, "pharmacy.supplier_name_required")
        if await self.repo.supplier_by_name(name) is not None:
            raise AppError(409, "pharmacy.supplier_exists", {"name": name})
        supplier = Supplier(
            id=new_ulid(),
            name=name,
            vat_number=data.get("vat_number"),
            email_enc=data.get("email"),
            phone_enc=data.get("phone"),
            active=True,
        )
        await self.repo.add_supplier(supplier)
        await self.audit.record(
            action="pharmacy.supplier_created",
            entity="supplier",
            entity_id=supplier.id,
            actor=actor,
            reason=name,
        )
        await self.session.commit()
        return supplier

    async def list_items(self, *, active_only: bool = False) -> list[PharmacyItem]:
        return await self.repo.items(active_only=active_only)

    async def create_item(
        self, *, actor: Actor, data: Mapping[str, Any]
    ) -> PharmacyItem:
        code = str(data.get("code") or "").strip().upper()
        name = str(data.get("name") or "").strip()
        if not code or len(name) < 2:
            raise AppError(422, "pharmacy.item_fields_required")
        if await self.repo.item_by_code(code) is not None:
            raise AppError(409, "pharmacy.item_exists", {"code": code})
        kind = str(data.get("kind") or "DRUG").upper()
        if kind not in enums.PHARMACY_ITEM_KINDS:
            raise AppError(422, "pharmacy.item_kind_invalid", {"kind": kind})
        item = PharmacyItem(
            id=new_ulid(),
            code=code,
            name=name,
            kind=kind,
            unit=str(data.get("unit") or "PZ"),
            atc_code=data.get("atc_code"),
            controlled_drug=bool(data.get("controlled_drug", False)),
            active=True,
        )
        await self.repo.add_item(item)
        await self.audit.record(
            action="pharmacy.item_created",
            entity="pharmacy_item",
            entity_id=item.id,
            actor=actor,
            reason=f"{code} kind={kind}",
        )
        await self.session.commit()
        return item

    async def update_item(
        self, *, actor: Actor, item_id: str, data: Mapping[str, Any]
    ) -> PharmacyItem:
        item = await self.repo.item(item_id)
        if item is None:
            raise AppError(404, "pharmacy.item_not_found")
        if data.get("name"):
            item.name = str(data["name"])
        if data.get("unit"):
            item.unit = str(data["unit"])
        if data.get("atc_code"):
            item.atc_code = str(data["atc_code"])
        if data.get("kind"):
            kind = str(data["kind"]).upper()
            if kind not in enums.PHARMACY_ITEM_KINDS:
                raise AppError(422, "pharmacy.item_kind_invalid", {"kind": kind})
            item.kind = kind
        if data.get("controlled_drug") is not None:
            item.controlled_drug = bool(data["controlled_drug"])
        if data.get("active") is not None:
            item.active = bool(data["active"])
        await self.session.flush()
        await self.audit.record(
            action="pharmacy.item_updated",
            entity="pharmacy_item",
            entity_id=item.id,
            actor=actor,
            reason="catalogo",
        )
        await self.session.commit()
        return item

    async def list_lots(self, item_id: str | None) -> list[PharmacyLot]:
        return await self.repo.lots(item_id)

    async def create_lot(
        self, *, actor: Actor, data: Mapping[str, Any]
    ) -> PharmacyLot:
        item = await self.repo.item(str(data.get("item_id") or ""))
        if item is None:
            raise AppError(404, "pharmacy.item_not_found")
        lot_number = str(data.get("lot_number") or "").strip().upper()
        if not lot_number:
            raise AppError(422, "pharmacy.lot_number_required")
        if await self.repo.lot_by_number(item.id, lot_number) is not None:
            raise AppError(409, "pharmacy.lot_exists", {"lot_number": lot_number})
        expiry = data.get("expiry_date")
        if not isinstance(expiry, date):
            raise AppError(422, "pharmacy.expiry_required")
        quantity = int(data.get("quantity") or 0)
        if quantity <= 0:
            raise AppError(422, "pharmacy.quantity_positive")
        supplier_id = data.get("supplier_id")
        if supplier_id and await self.repo.supplier(str(supplier_id)) is None:
            raise AppError(404, "pharmacy.supplier_not_found")
        lot = PharmacyLot(
            id=new_ulid(),
            item_id=item.id,
            lot_number=lot_number,
            expiry_date=expiry,
            quantity_received=quantity,
            unit_cost=_decimal(data.get("unit_cost")),
            supplier_id=str(supplier_id) if supplier_id else None,
            status="ACTIVE" if expiry >= utcnow().date() else "EXPIRED",
        )
        await self.repo.add_lot(lot)
        await self.repo.add_movement(
            StockMovement(
                id=new_ulid(),
                item_id=item.id,
                lot_id=lot.id,
                movement_type="RECEIPT",
                quantity=quantity,
                occurred_at=utcnow(),
                actor_id=actor.user_id or "",
                reference_document=data.get("reference_document"),
                reason="Carico iniziale lotto",
            )
        )
        await self.session.flush()
        await self.audit.record(
            action="pharmacy.lot_created",
            entity="pharmacy_lot",
            entity_id=lot.id,
            actor=actor,
            reason=f"{item.code} lotto={lot_number} qty={quantity}",
        )
        await self.session.commit()
        return lot

    # -- movimenti --------------------------------------------------------
    async def create_movement(
        self, *, actor: Actor, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        item = await self.repo.item(str(data.get("item_id") or ""))
        if item is None:
            raise AppError(404, "pharmacy.item_not_found")
        movement_type = str(data.get("movement_type") or "").upper()
        if movement_type not in enums.STOCK_MOVEMENT_TYPES:
            raise AppError(
                422, "pharmacy.movement_type_invalid", {"movement_type": movement_type}
            )
        quantity = int(data.get("quantity") or 0)
        if quantity == 0:
            raise AppError(422, "pharmacy.quantity_nonzero")
        if movement_type != "ADJUSTMENT_INVENTORY" and quantity < 0:
            raise AppError(422, "pharmacy.quantity_positive")
        if movement_type == "ADJUSTMENT_INVENTORY":
            reason = str(data.get("reason") or "").strip()
            if len(reason) < 10:
                raise AppError(422, "pharmacy.adjustment_reason_required")
        lot_id = data.get("lot_id")
        lot = None
        if lot_id:
            lot = await self.repo.lot(str(lot_id))
            if lot is None or lot.item_id != item.id:
                raise AppError(404, "pharmacy.lot_not_found", {"lot_id": lot_id})
        if movement_type in ("RECEIPT", "RETURN", "DISPOSAL_EXPIRED") and lot is None:
            raise AppError(422, "pharmacy.lot_required", {"movement_type": movement_type})
        department_id = data.get("department_id")
        patient_id = data.get("patient_id")
        er_access_id = data.get("er_access_id")
        if movement_type == "ISSUE_DEPARTMENT":
            if not department_id:
                raise AppError(422, "pharmacy.department_required")
            if await self.repo.department(str(department_id)) is None:
                raise AppError(404, "department.not_found")
        if movement_type == "ISSUE_PATIENT":
            if not patient_id:
                raise AppError(422, "pharmacy.patient_required")
            if await self.repo.patient(str(patient_id)) is None:
                raise AppError(404, "patient.not_found")
        if movement_type == "ISSUE_ER" and not er_access_id:
            raise AppError(422, "pharmacy.er_access_required")
        if movement_type in ("ISSUE_DEPARTMENT", "ISSUE_PATIENT", "ISSUE_ER", "DISPOSAL_EXPIRED"):
            if lot is not None:
                balance = await self.repo.lot_balance(lot.id)
                if balance < quantity:
                    raise AppError(
                        409,
                        "pharmacy.insufficient_stock",
                        {"lot_id": lot.id, "available": balance, "requested": quantity},
                    )
            elif await self.repo.item_balance(item.id) < quantity:
                raise AppError(409, "pharmacy.insufficient_stock", {"requested": quantity})
        if movement_type == "RECEIPT" and lot is not None:
            lot.quantity_received += quantity
            if lot.status == "EXPIRED" and lot.expiry_date >= utcnow().date():
                lot.status = "ACTIVE"
        movement = StockMovement(
            id=new_ulid(),
            item_id=item.id,
            lot_id=lot.id if lot else None,
            movement_type=movement_type,
            quantity=quantity,
            to_department_id=str(department_id) if department_id else None,
            to_patient_id=str(patient_id) if patient_id else None,
            er_access_id=str(er_access_id) if er_access_id else None,
            reason=data.get("reason"),
            occurred_at=utcnow(),
            actor_id=actor.user_id or "",
            reference_document=data.get("reference_document"),
        )
        await self.repo.add_movement(movement)
        await self.session.flush()
        await self.audit.record(
            action="pharmacy.movement_created",
            entity="stock_movement",
            entity_id=movement.id,
            patient_id=str(patient_id) if patient_id else None,
            actor=actor,
            reason=f"{movement_type} {item.code} qty={quantity}",
        )
        await self.session.commit()
        return self._movement_view(movement, item)

    def _movement_view(
        self, movement: StockMovement, item: PharmacyItem
    ) -> dict[str, Any]:
        sign = 1 if movement.movement_type in ("RECEIPT", "RETURN", "ADJUSTMENT_INVENTORY") else -1
        return {
            "id": movement.id,
            "item_id": item.id,
            "item_code": item.code,
            "item_name": item.name,
            "movement_type": movement.movement_type,
            "quantity": movement.quantity,
            "signed_quantity": sign * movement.quantity,
            "lot_id": movement.lot_id,
            "to_department_id": movement.to_department_id,
            "to_patient_id": movement.to_patient_id,
            "er_access_id": movement.er_access_id,
            "reason": movement.reason,
            "occurred_at": movement.occurred_at,
            "reference_document": movement.reference_document,
        }

    async def movements(self, *, item_id: str | None, limit: int) -> list[dict]:
        item = None
        if item_id:
            item = await self.repo.item(item_id)
        rows = await self.repo.movements(item_id=item_id, limit=limit)
        result = []
        for movement in rows:
            current = item or await self.repo.item(movement.item_id)
            if current is not None:
                result.append(self._movement_view(movement, current))
        return result

    async def stock(
        self, *, item_id: str | None, department_id: str | None
    ) -> dict[str, Any]:
        if department_id:
            rows = await self.repo.department_stock(department_id)
            return {"department_id": department_id, "rows": rows}
        rows = await self.repo.stock(item_id=item_id)
        cleaned = [
            {
                "item_id": row["item_id"],
                "code": row["code"],
                "name": row["name"],
                "unit": row["unit"],
                "lot_id": row["lot_id"],
                "lot_number": row["lot_number"],
                "expiry_date": row["expiry_date"],
                "quantity": int(row["quantity"] or 0),
            }
            for row in rows
        ]
        return {"department_id": None, "rows": cleaned}

    # -- soglie e allerte -------------------------------------------------
    async def thresholds(self) -> list[StockThreshold]:
        return await self.repo.thresholds()

    async def set_threshold(
        self, *, actor: Actor, data: Mapping[str, Any]
    ) -> StockThreshold:
        item = await self.repo.item(str(data.get("item_id") or ""))
        if item is None:
            raise AppError(404, "pharmacy.item_not_found")
        department_id = data.get("department_id")
        if department_id and await self.repo.department(str(department_id)) is None:
            raise AppError(404, "department.not_found")
        threshold = await self.repo.threshold(
            item.id, str(department_id) if department_id else None
        )
        minimum = int(data.get("min_quantity") or 0)
        if minimum < 0:
            raise AppError(422, "pharmacy.threshold_invalid")
        if threshold is None:
            threshold = StockThreshold(
                id=new_ulid(),
                item_id=item.id,
                department_id=str(department_id) if department_id else None,
                min_quantity=minimum,
                reorder_quantity=data.get("reorder_quantity"),
            )
            await self.repo.add_threshold(threshold)
            action = "pharmacy.threshold_created"
        else:
            threshold.min_quantity = minimum
            if data.get("reorder_quantity") is not None:
                threshold.reorder_quantity = data["reorder_quantity"]
            action = "pharmacy.threshold_updated"
        await self.session.flush()
        await self.audit.record(
            action=action,
            entity="stock_threshold",
            entity_id=threshold.id,
            actor=actor,
            reason=f"{item.code} min={minimum}",
        )
        await self.session.commit()
        return threshold

    async def alerts(self) -> dict[str, Any]:
        today = utcnow().date()
        expiring = await self.repo.expiring_lots(today + timedelta(days=_EXPIRY_ALERT_DAYS))
        lot_alerts = []
        for row in expiring:
            days_left = (row["expiry_date"] - today).days
            lot_alerts.append(
                {
                    "type": "LOT_EXPIRED" if days_left < 0 else "LOT_EXPIRING",
                    "lot_id": row["id"],
                    "lot_number": row["lot_number"],
                    "item_code": row["code"],
                    "item_name": row["name"],
                    "expiry_date": row["expiry_date"],
                    "days_left": days_left,
                }
            )
        low_stock = []
        for threshold in await self.repo.thresholds():
            item = await self.repo.item(threshold.item_id)
            if item is None:
                continue
            quantity = (
                sum(
                    row["quantity"]
                    for row in await self.repo.department_stock(threshold.department_id)
                    if row["item_id"] == item.id
                )
                if threshold.department_id
                else await self.repo.item_balance(item.id)
            )
            if quantity <= threshold.min_quantity:
                low_stock.append(
                    {
                        "type": "LOW_STOCK",
                        "item_id": item.id,
                        "item_code": item.code,
                        "item_name": item.name,
                        "department_id": threshold.department_id,
                        "quantity": quantity,
                        "min_quantity": threshold.min_quantity,
                        "reorder_quantity": threshold.reorder_quantity,
                    }
                )
        kits = []
        for kit in await self.repo.kits():
            latest = await self.repo.latest_check(kit.id)
            if latest is None or not latest.complete:
                kits.append(
                    {
                        "type": "KIT_CHECK_INCOMPLETE",
                        "kit_id": kit.id,
                        "code": kit.code,
                        "name": kit.name,
                        "last_checked_at": kit.last_checked_at,
                    }
                )
        return {
            "generated_at": utcnow(),
            "lots": lot_alerts,
            "low_stock": low_stock,
            "kits": kits,
            "total_value_central": float(await self.repo.total_value()),
        }

    # -- kit di emergenza -------------------------------------------------
    async def kits(self) -> list[dict[str, Any]]:
        result = []
        for kit in await self.repo.kits():
            latest = await self.repo.latest_check(kit.id)
            result.append(
                {
                    "id": kit.id,
                    "code": kit.code,
                    "name": kit.name,
                    "department_id": kit.department_id,
                    "last_checked_at": kit.last_checked_at,
                    "complete": bool(latest.complete) if latest else False,
                    "last_check_at": latest.checked_at if latest else None,
                }
            )
        return result

    async def create_kit(
        self, *, actor: Actor, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        code = str(data.get("code") or "").strip().upper()
        name = str(data.get("name") or "").strip()
        if not code or len(name) < 2:
            raise AppError(422, "pharmacy.kit_fields_required")
        if await self.repo.kit_by_code(code) is not None:
            raise AppError(409, "pharmacy.kit_exists", {"code": code})
        department_id = data.get("department_id")
        if department_id and await self.repo.department(str(department_id)) is None:
            raise AppError(404, "department.not_found")
        kit = EmergencyKit(
            id=new_ulid(),
            code=code,
            name=name,
            department_id=str(department_id) if department_id else None,
        )
        await self.repo.add_kit(kit)
        for entry in data.get("items") or []:
            item = await self.repo.item(str(entry.get("item_id") or ""))
            if item is None:
                raise AppError(404, "pharmacy.item_not_found", {"item_id": entry.get("item_id")})
            quantity = int(entry.get("required_quantity") or 0)
            if quantity < 1:
                raise AppError(422, "pharmacy.kit_quantity_invalid")
            await self.repo.add_kit_item(
                EmergencyKitItem(
                    id=new_ulid(),
                    kit_id=kit.id,
                    item_id=item.id,
                    required_quantity=quantity,
                )
            )
        await self.session.flush()
        await self.audit.record(
            action="pharmacy.kit_created",
            entity="emergency_kit",
            entity_id=kit.id,
            actor=actor,
            reason=code,
        )
        await self.session.commit()
        return await self.kit_detail(kit.id)

    async def kit_detail(self, kit_id: str) -> dict[str, Any]:
        kit = await self.repo.kit(kit_id)
        if kit is None:
            raise AppError(404, "pharmacy.kit_not_found")
        items = []
        for row in await self.repo.kit_items(kit.id):
            items.append(
                {
                    **row,
                    "available_central": await self.repo.item_balance(row["item_id"]),
                }
            )
        latest = await self.repo.latest_check(kit.id)
        checks = [
            {
                "id": check.id,
                "checked_at": check.checked_at,
                "checked_by": check.checked_by,
                "complete": check.complete,
                "discrepancies": check.discrepancies_enc,
            }
            for check in await self.repo.checks(kit.id)
        ]
        return {
            "kit": {
                "id": kit.id,
                "code": kit.code,
                "name": kit.name,
                "department_id": kit.department_id,
                "last_checked_at": kit.last_checked_at,
                "complete": bool(latest.complete) if latest else False,
            },
            "items": items,
            "checks": checks,
        }

    async def check_kit(
        self, *, actor: Actor, kit_id: str, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        kit = await self.repo.kit(kit_id)
        if kit is None:
            raise AppError(404, "pharmacy.kit_not_found")
        complete = bool(data.get("complete"))
        discrepancies = str(data.get("discrepancies") or "").strip()
        if not complete and len(discrepancies) < 10:
            raise AppError(422, "pharmacy.kit_discrepancies_required")
        signature_id = data.get("signature_capture_id")
        check = KitCheck(
            id=new_ulid(),
            kit_id=kit.id,
            checked_at=utcnow(),
            checked_by=actor.user_id or "",
            complete=complete,
            discrepancies_enc=discrepancies or None,
            signature_capture_id=str(signature_id) if signature_id else None,
        )
        await self.repo.add_check(check)
        kit.last_checked_at = check.checked_at
        if not complete:
            self.session.add(
                ComplianceDeadline(
                    id=new_ulid(),
                    kind="KIT_CHECK",
                    reference_id=kit.id,
                    due_at=naive_utc(datetime.now(UTC) + timedelta(days=3)),
                    status="OPEN",
                    owner_id=actor.user_id,
                    notes_enc=f"Kit {kit.code}: controllo incompleto",
                )
            )
        await self.session.flush()
        await self.audit.record(
            action="pharmacy.kit_checked",
            entity="emergency_kit",
            entity_id=kit.id,
            actor=actor,
            reason=f"completo={complete}",
        )
        await self.session.commit()
        return await self.kit_detail(kit.id)

    async def consumption(
        self, *, start: date, end: date, department_id: str | None
    ) -> list[dict]:
        if end < start:
            raise AppError(422, "pharmacy.period_invalid")
        rows = await self.repo.consumption(
            start=datetime.combine(start, time.min),
            end=datetime.combine(end, time.max),
            department_id=department_id,
        )
        return [
            {**row, "quantity": int(row["quantity"] or 0)} for row in rows
        ]


__all__ = ["PharmacyService"]
