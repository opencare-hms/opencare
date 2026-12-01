# SPDX-License-Identifier: AGPL-3.0-or-later
"""Endpoint di fatturazione e cassa (docs/04 §14) con catalogo esenzioni."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response

from opencare.api.deps import (
    client_info,
    get_billing_service,
    request_id,
    require_permission,
)
from opencare.schemas.billing import (
    AgreementCreateRequest,
    AgreementOut,
    CashSessionCloseRequest,
    CashSessionCreateRequest,
    CashSessionOut,
    ChargeCreateRequest,
    ChargeItemCreateRequest,
    ChargeOut,
    ExemptionCreateRequest,
    ExemptionOut,
    InvoiceCreateRequest,
    InvoiceOut,
    PatientExemptionCreateRequest,
    PatientExemptionOut,
    PaymentCreateRequest,
    PriceItemCreateRequest,
    PriceItemOut,
    PriceListCreateRequest,
    PriceListOut,
    TicketCreateRequest,
)
from opencare.services.auth import Authentication
from opencare.services.billing import BillingService

router = APIRouter(prefix="/billing", tags=["billing"])
catalog_router = APIRouter(tags=["billing-catalog"])


def _actor(request: Request, authentication: Authentication):
    ip, user_agent = client_info(request)
    return authentication.actor(ip=ip, user_agent=user_agent, request_id=request_id(request))


@router.get("/price-lists", response_model=list[PriceListOut])
async def list_price_lists(
    authentication: Authentication = Depends(require_permission("billing.read")),
    service: BillingService = Depends(get_billing_service),
) -> list[PriceListOut]:
    del authentication
    return [PriceListOut.model_validate(row) for row in await service.price_lists()]


@router.post("/price-lists", response_model=PriceListOut, status_code=201)
async def create_price_list(
    payload: PriceListCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("billing.manage")),
    service: BillingService = Depends(get_billing_service),
) -> PriceListOut:
    row = await service.create_price_list(
        actor=_actor(request, authentication), data=payload.model_dump()
    )
    return PriceListOut.model_validate(row)


@router.get("/price-lists/{price_list_id}/items", response_model=list[PriceItemOut])
async def list_price_items(
    price_list_id: str,
    authentication: Authentication = Depends(require_permission("billing.read")),
    service: BillingService = Depends(get_billing_service),
) -> list[PriceItemOut]:
    del authentication
    return [
        PriceItemOut.model_validate(row)
        for row in await service.price_items(price_list_id)
    ]


@router.post(
    "/price-lists/{price_list_id}/items", response_model=PriceItemOut, status_code=201
)
async def add_price_item(
    price_list_id: str,
    payload: PriceItemCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("billing.manage")),
    service: BillingService = Depends(get_billing_service),
) -> PriceItemOut:
    row = await service.add_price_item(
        actor=_actor(request, authentication),
        price_list_id=price_list_id,
        data=payload.model_dump(),
    )
    return PriceItemOut.model_validate(row)


@router.post("/charges", response_model=ChargeOut, status_code=201)
async def create_charge(
    payload: ChargeCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("billing.manage")),
    service: BillingService = Depends(get_billing_service),
) -> ChargeOut:
    view = await service.create_charge(
        actor=_actor(request, authentication), data=payload.model_dump(exclude_none=True)
    )
    return ChargeOut(**view)


@router.get("/charges/{charge_id}", response_model=ChargeOut)
async def charge_detail(
    charge_id: str,
    authentication: Authentication = Depends(require_permission("billing.read")),
    service: BillingService = Depends(get_billing_service),
) -> ChargeOut:
    del authentication
    return ChargeOut(**await service.charge_detail(charge_id))


@router.post("/charges/{charge_id}/items", response_model=ChargeOut)
async def add_charge_item(
    charge_id: str,
    payload: ChargeItemCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("billing.manage")),
    service: BillingService = Depends(get_billing_service),
) -> ChargeOut:
    view = await service.add_item(
        actor=_actor(request, authentication),
        charge_id=charge_id,
        data=payload.model_dump(exclude_none=True),
    )
    return ChargeOut(**view)


@router.post("/charges/{charge_id}/ticket", response_model=ChargeOut)
async def add_ticket(
    charge_id: str,
    payload: TicketCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("billing.manage")),
    service: BillingService = Depends(get_billing_service),
) -> ChargeOut:
    view = await service.add_ticket(
        actor=_actor(request, authentication),
        charge_id=charge_id,
        data=payload.model_dump(),
    )
    return ChargeOut(**view)


@router.post("/charges/{charge_id}/payments", response_model=ChargeOut)
async def add_payment(
    charge_id: str,
    payload: PaymentCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("billing.cash")),
    service: BillingService = Depends(get_billing_service),
) -> ChargeOut:
    view = await service.add_payment(
        actor=_actor(request, authentication),
        charge_id=charge_id,
        data=payload.model_dump(),
    )
    return ChargeOut(**view)


@router.post("/charges/{charge_id}/close", response_model=ChargeOut)
async def close_charge(
    charge_id: str,
    request: Request,
    authentication: Authentication = Depends(require_permission("billing.manage")),
    service: BillingService = Depends(get_billing_service),
) -> ChargeOut:
    view = await service.close_charge(
        actor=_actor(request, authentication), charge_id=charge_id
    )
    return ChargeOut(**view)


@router.post("/invoices", response_model=InvoiceOut, status_code=201)
async def create_invoice(
    payload: InvoiceCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("billing.invoice")),
    service: BillingService = Depends(get_billing_service),
) -> InvoiceOut:
    row = await service.create_invoice(
        actor=_actor(request, authentication), data=payload.model_dump(exclude_none=True)
    )
    return InvoiceOut(**row)


@router.get("/invoices/{invoice_id}/pdf")
async def invoice_pdf(
    invoice_id: str,
    authentication: Authentication = Depends(require_permission("billing.read")),
    service: BillingService = Depends(get_billing_service),
) -> Response:
    del authentication
    return Response(
        content=await service.invoice_pdf(invoice_id),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="fattura-{invoice_id}.pdf"'
        },
    )


@router.get("/cash-sessions", response_model=list[CashSessionOut])
async def list_cash_sessions(
    authentication: Authentication = Depends(require_permission("billing.cash")),
    service: BillingService = Depends(get_billing_service),
) -> list[CashSessionOut]:
    del authentication
    return [CashSessionOut.model_validate(row) for row in await service.cash_sessions()]


@router.post("/cash-sessions", response_model=CashSessionOut, status_code=201)
async def open_cash_session(
    payload: CashSessionCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("billing.cash")),
    service: BillingService = Depends(get_billing_service),
) -> CashSessionOut:
    row = await service.open_cash_session(
        actor=_actor(request, authentication), data=payload.model_dump()
    )
    return CashSessionOut.model_validate(row)


@router.post("/cash-sessions/{session_id}/close", response_model=CashSessionOut)
async def close_cash_session(
    session_id: str,
    payload: CashSessionCloseRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("billing.cash")),
    service: BillingService = Depends(get_billing_service),
) -> CashSessionOut:
    row = await service.close_cash_session(
        actor=_actor(request, authentication),
        session_id=session_id,
        data=payload.model_dump(),
    )
    return CashSessionOut.model_validate(row)


@router.get("/receipts/{payment_id}/pdf")
async def receipt_pdf(
    payment_id: str,
    authentication: Authentication = Depends(require_permission("billing.read")),
    service: BillingService = Depends(get_billing_service),
) -> Response:
    del authentication
    data, label = await service.receipt_pdf(payment_id)
    return Response(
        content=data,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="ricevuta-{label}.pdf"',
            "X-Receipt-Number": label,
        },
    )


@router.post(
    "/patients/{patient_id}/exemptions",
    response_model=PatientExemptionOut,
    status_code=201,
)
async def assign_patient_exemption(
    patient_id: str,
    payload: PatientExemptionCreateRequest,
    request: Request,
    authentication: Authentication = Depends(
        require_permission("billing.exemption.manage")
    ),
    service: BillingService = Depends(get_billing_service),
) -> PatientExemptionOut:
    row = await service.assign_exemption(
        actor=_actor(request, authentication),
        patient_id=patient_id,
        data=payload.model_dump(exclude_none=True),
    )
    return PatientExemptionOut.model_validate(row)


@catalog_router.get("/exemptions", response_model=list[ExemptionOut])
async def list_exemptions(
    authentication: Authentication = Depends(
        require_permission("billing.exemption.manage")
    ),
    service: BillingService = Depends(get_billing_service),
) -> list[ExemptionOut]:
    del authentication
    return [ExemptionOut.model_validate(row) for row in await service.exemptions()]


@catalog_router.post("/exemptions", response_model=ExemptionOut, status_code=201)
async def create_exemption(
    payload: ExemptionCreateRequest,
    request: Request,
    authentication: Authentication = Depends(
        require_permission("billing.exemption.manage")
    ),
    service: BillingService = Depends(get_billing_service),
) -> ExemptionOut:
    row = await service.create_exemption(
        actor=_actor(request, authentication), data=payload.model_dump()
    )
    return ExemptionOut.model_validate(row)


@catalog_router.get("/insurance-agreements", response_model=list[AgreementOut])
async def list_agreements(
    authentication: Authentication = Depends(require_permission("billing.manage")),
    service: BillingService = Depends(get_billing_service),
) -> list[AgreementOut]:
    del authentication
    return [AgreementOut.model_validate(row) for row in await service.agreements()]


@catalog_router.post("/insurance-agreements", response_model=AgreementOut, status_code=201)
async def create_agreement(
    payload: AgreementCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("billing.manage")),
    service: BillingService = Depends(get_billing_service),
) -> AgreementOut:
    row = await service.create_agreement(
        actor=_actor(request, authentication), data=payload.model_dump()
    )
    return AgreementOut.model_validate(row)
