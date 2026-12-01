# SPDX-License-Identifier: AGPL-3.0-or-later
"""Endpoint di farmacia e magazzino (docs/04 §12)."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query, Request

from opencare.api.deps import (
    client_info,
    get_pharmacy_service,
    request_id,
    require_permission,
)
from opencare.schemas.pharmacy import (
    AlertsOut,
    ConsumptionRowOut,
    ItemCreateRequest,
    ItemOut,
    ItemUpdateRequest,
    KitCheckRequest,
    KitCreateRequest,
    KitDetailOut,
    KitSummaryOut,
    LotCreateRequest,
    LotOut,
    MovementCreateRequest,
    MovementOut,
    StockOut,
    SupplierCreateRequest,
    SupplierOut,
    ThresholdCreateRequest,
    ThresholdOut,
)
from opencare.services.auth import Authentication
from opencare.services.pharmacy import PharmacyService

router = APIRouter(prefix="/pharmacy", tags=["pharmacy"])


def _actor(request: Request, authentication: Authentication):
    ip, user_agent = client_info(request)
    return authentication.actor(ip=ip, user_agent=user_agent, request_id=request_id(request))


@router.get("/items", response_model=list[ItemOut])
async def list_items(
    active_only: bool = Query(default=False),
    authentication: Authentication = Depends(require_permission("pharmacy.read")),
    service: PharmacyService = Depends(get_pharmacy_service),
) -> list[ItemOut]:
    del authentication
    rows = await service.list_items(active_only=active_only)
    return [ItemOut.model_validate(row) for row in rows]


@router.post("/items", response_model=ItemOut, status_code=201)
async def create_item(
    payload: ItemCreateRequest,
    request: Request,
    authentication: Authentication = Depends(
        require_permission("pharmacy.catalog.manage")
    ),
    service: PharmacyService = Depends(get_pharmacy_service),
) -> ItemOut:
    row = await service.create_item(
        actor=_actor(request, authentication), data=payload.model_dump()
    )
    return ItemOut.model_validate(row)


@router.patch("/items/{item_id}", response_model=ItemOut)
async def update_item(
    item_id: str,
    payload: ItemUpdateRequest,
    request: Request,
    authentication: Authentication = Depends(
        require_permission("pharmacy.catalog.manage")
    ),
    service: PharmacyService = Depends(get_pharmacy_service),
) -> ItemOut:
    row = await service.update_item(
        actor=_actor(request, authentication),
        item_id=item_id,
        data=payload.model_dump(exclude_none=True),
    )
    return ItemOut.model_validate(row)


@router.get("/suppliers", response_model=list[SupplierOut])
async def list_suppliers(
    authentication: Authentication = Depends(require_permission("pharmacy.read")),
    service: PharmacyService = Depends(get_pharmacy_service),
) -> list[SupplierOut]:
    del authentication
    return [SupplierOut.model_validate(row) for row in await service.list_suppliers()]


@router.post("/suppliers", response_model=SupplierOut, status_code=201)
async def create_supplier(
    payload: SupplierCreateRequest,
    request: Request,
    authentication: Authentication = Depends(
        require_permission("pharmacy.catalog.manage")
    ),
    service: PharmacyService = Depends(get_pharmacy_service),
) -> SupplierOut:
    row = await service.create_supplier(
        actor=_actor(request, authentication), data=payload.model_dump()
    )
    return SupplierOut.model_validate(row)


@router.get("/lots", response_model=list[LotOut])
async def list_lots(
    item_id: str | None = Query(default=None),
    authentication: Authentication = Depends(require_permission("pharmacy.read")),
    service: PharmacyService = Depends(get_pharmacy_service),
) -> list[LotOut]:
    del authentication
    return [LotOut.model_validate(row) for row in await service.list_lots(item_id)]


@router.post("/lots", response_model=LotOut, status_code=201)
async def create_lot(
    payload: LotCreateRequest,
    request: Request,
    authentication: Authentication = Depends(
        require_permission("pharmacy.stock.manage")
    ),
    service: PharmacyService = Depends(get_pharmacy_service),
) -> LotOut:
    row = await service.create_lot(
        actor=_actor(request, authentication), data=payload.model_dump()
    )
    return LotOut.model_validate(row)


@router.get("/movements", response_model=list[MovementOut])
async def list_movements(
    item_id: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    authentication: Authentication = Depends(require_permission("pharmacy.read")),
    service: PharmacyService = Depends(get_pharmacy_service),
) -> list[MovementOut]:
    del authentication
    rows = await service.movements(item_id=item_id, limit=limit)
    return [MovementOut(**row) for row in rows]


@router.post("/movements", response_model=MovementOut, status_code=201)
async def create_movement(
    payload: MovementCreateRequest,
    request: Request,
    authentication: Authentication = Depends(
        require_permission("pharmacy.stock.manage")
    ),
    service: PharmacyService = Depends(get_pharmacy_service),
) -> MovementOut:
    row = await service.create_movement(
        actor=_actor(request, authentication),
        data=payload.model_dump(exclude_none=True),
    )
    return MovementOut(**row)


@router.get("/stock", response_model=StockOut)
async def stock(
    item_id: str | None = Query(default=None),
    department_id: str | None = Query(default=None),
    authentication: Authentication = Depends(require_permission("pharmacy.read")),
    service: PharmacyService = Depends(get_pharmacy_service),
) -> StockOut:
    del authentication
    return StockOut(**await service.stock(item_id=item_id, department_id=department_id))


@router.get("/alerts", response_model=AlertsOut)
async def alerts(
    authentication: Authentication = Depends(require_permission("pharmacy.read")),
    service: PharmacyService = Depends(get_pharmacy_service),
) -> AlertsOut:
    del authentication
    return AlertsOut(**await service.alerts())


@router.get("/thresholds", response_model=list[ThresholdOut])
async def list_thresholds(
    authentication: Authentication = Depends(require_permission("pharmacy.read")),
    service: PharmacyService = Depends(get_pharmacy_service),
) -> list[ThresholdOut]:
    del authentication
    return [ThresholdOut.model_validate(row) for row in await service.thresholds()]


@router.post("/thresholds", response_model=ThresholdOut)
async def set_threshold(
    payload: ThresholdCreateRequest,
    request: Request,
    authentication: Authentication = Depends(
        require_permission("pharmacy.stock.manage")
    ),
    service: PharmacyService = Depends(get_pharmacy_service),
) -> ThresholdOut:
    row = await service.set_threshold(
        actor=_actor(request, authentication), data=payload.model_dump()
    )
    return ThresholdOut.model_validate(row)


@router.get("/emergency-kits", response_model=list[KitSummaryOut])
async def list_kits(
    authentication: Authentication = Depends(require_permission("pharmacy.read")),
    service: PharmacyService = Depends(get_pharmacy_service),
) -> list[KitSummaryOut]:
    del authentication
    return [KitSummaryOut(**row) for row in await service.kits()]


@router.post("/emergency-kits", response_model=KitDetailOut, status_code=201)
async def create_kit(
    payload: KitCreateRequest,
    request: Request,
    authentication: Authentication = Depends(
        require_permission("pharmacy.catalog.manage")
    ),
    service: PharmacyService = Depends(get_pharmacy_service),
) -> KitDetailOut:
    row = await service.create_kit(
        actor=_actor(request, authentication),
        data=payload.model_dump(),
    )
    return KitDetailOut(**row)


@router.get("/emergency-kits/{kit_id}", response_model=KitDetailOut)
async def kit_detail(
    kit_id: str,
    authentication: Authentication = Depends(require_permission("pharmacy.read")),
    service: PharmacyService = Depends(get_pharmacy_service),
) -> KitDetailOut:
    del authentication
    return KitDetailOut(**await service.kit_detail(kit_id))


@router.post("/emergency-kits/{kit_id}/checks", response_model=KitDetailOut)
async def check_kit(
    kit_id: str,
    payload: KitCheckRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("pharmacy.kit.check")),
    service: PharmacyService = Depends(get_pharmacy_service),
) -> KitDetailOut:
    row = await service.check_kit(
        actor=_actor(request, authentication),
        kit_id=kit_id,
        data=payload.model_dump(exclude_none=True),
    )
    return KitDetailOut(**row)


@router.get("/reports/consumption", response_model=list[ConsumptionRowOut])
async def consumption(
    start: date,
    end: date,
    department_id: str | None = Query(default=None),
    authentication: Authentication = Depends(require_permission("pharmacy.read")),
    service: PharmacyService = Depends(get_pharmacy_service),
) -> list[ConsumptionRowOut]:
    del authentication
    rows = await service.consumption(start=start, end=end, department_id=department_id)
    return [ConsumptionRowOut(**row) for row in rows]
