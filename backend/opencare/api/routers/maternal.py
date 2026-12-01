# SPDX-License-Identifier: AGPL-3.0-or-later
"""Endpoint materno-infantili e vaccinali (docs/04 §13)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request, Response

from opencare.api.deps import (
    client_info,
    get_maternal_service,
    request_id,
    require_permission,
)
from opencare.schemas.maternal import (
    DeliveryCreateRequest,
    DeliveryDetailOut,
    DueVaccinationOut,
    NewbornCreateRequest,
    PregnancyCreateRequest,
    PregnancyDetailOut,
    PrenatalVisitCreateRequest,
    VaccinationCreateRequest,
    VaccinationOut,
    VaccineCreateRequest,
    VaccineOut,
)
from opencare.services.auth import Authentication
from opencare.services.maternal import MaternalService

router = APIRouter(tags=["maternal"])
vaccination_router = APIRouter(tags=["vaccinations"])


def _actor(request: Request, authentication: Authentication):
    ip, user_agent = client_info(request)
    return authentication.actor(ip=ip, user_agent=user_agent, request_id=request_id(request))


@router.post("/maternal/pregnancies", response_model=PregnancyDetailOut, status_code=201)
async def open_pregnancy(
    payload: PregnancyCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("maternal.manage")),
    service: MaternalService = Depends(get_maternal_service),
) -> PregnancyDetailOut:
    view = await service.create_pregnancy(
        actor=_actor(request, authentication), data=payload.model_dump()
    )
    return PregnancyDetailOut(**view)


@router.get("/maternal/pregnancies/{pregnancy_id}", response_model=PregnancyDetailOut)
async def pregnancy_detail(
    pregnancy_id: str,
    authentication: Authentication = Depends(require_permission("maternal.read")),
    service: MaternalService = Depends(get_maternal_service),
) -> PregnancyDetailOut:
    del authentication
    return PregnancyDetailOut(**await service.pregnancy_detail(pregnancy_id))


@router.post(
    "/maternal/pregnancies/{pregnancy_id}/visits",
    response_model=PregnancyDetailOut,
    status_code=201,
)
async def add_prenatal_visit(
    pregnancy_id: str,
    payload: PrenatalVisitCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("maternal.manage")),
    service: MaternalService = Depends(get_maternal_service),
) -> PregnancyDetailOut:
    view = await service.add_visit(
        actor=_actor(request, authentication),
        pregnancy_id=pregnancy_id,
        data=payload.model_dump(exclude_none=True),
    )
    return PregnancyDetailOut(**view)


@router.post(
    "/maternal/pregnancies/{pregnancy_id}/delivery",
    response_model=DeliveryDetailOut,
    status_code=201,
)
async def record_delivery(
    pregnancy_id: str,
    payload: DeliveryCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("maternal.delivery")),
    service: MaternalService = Depends(get_maternal_service),
) -> DeliveryDetailOut:
    data = payload.model_dump()
    data["newborns"] = [
        NewbornCreateRequest(**entry).model_dump(exclude_none=True)
        for entry in data.get("newborns") or []
    ]
    view = await service.record_delivery(
        actor=_actor(request, authentication), pregnancy_id=pregnancy_id, data=data
    )
    return DeliveryDetailOut(**view)


@router.get("/maternal/deliveries/{delivery_id}", response_model=DeliveryDetailOut)
async def delivery_detail(
    delivery_id: str,
    authentication: Authentication = Depends(require_permission("maternal.read")),
    service: MaternalService = Depends(get_maternal_service),
) -> DeliveryDetailOut:
    del authentication
    return DeliveryDetailOut(**await service.delivery_detail(delivery_id))


@vaccination_router.get("/vaccines", response_model=list[VaccineOut])
async def list_vaccines(
    active_only: bool = Query(default=False),
    authentication: Authentication = Depends(require_permission("vaccination.read")),
    service: MaternalService = Depends(get_maternal_service),
) -> list[VaccineOut]:
    del authentication
    return [
        VaccineOut.model_validate(row)
        for row in await service.vaccines(active_only=active_only)
    ]


@vaccination_router.post("/vaccines", response_model=VaccineOut, status_code=201)
async def create_vaccine(
    payload: VaccineCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("admin.config.write")),
    service: MaternalService = Depends(get_maternal_service),
) -> VaccineOut:
    row = await service.create_vaccine(
        actor=_actor(request, authentication), data=payload.model_dump()
    )
    return VaccineOut.model_validate(row)


@vaccination_router.get("/vaccinations", response_model=list[VaccinationOut])
async def list_vaccinations(
    patient_id: str | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=500),
    authentication: Authentication = Depends(require_permission("vaccination.read")),
    service: MaternalService = Depends(get_maternal_service),
) -> list[VaccinationOut]:
    del authentication
    rows = await service.vaccinations(patient_id=patient_id, limit=limit)
    return [VaccinationOut(**row) for row in rows]


@vaccination_router.post("/vaccinations", response_model=VaccinationOut, status_code=201)
async def add_vaccination(
    payload: VaccinationCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("vaccination.manage")),
    service: MaternalService = Depends(get_maternal_service),
) -> VaccinationOut:
    row = await service.add_vaccination(
        actor=_actor(request, authentication),
        data=payload.model_dump(exclude_none=True),
    )
    return VaccinationOut(**row)


@vaccination_router.get("/vaccinations/due", response_model=list[DueVaccinationOut])
async def due_vaccinations(
    patient_id: str | None = Query(default=None),
    within_days: int = Query(default=30, ge=0, le=365),
    authentication: Authentication = Depends(require_permission("vaccination.read")),
    service: MaternalService = Depends(get_maternal_service),
) -> list[DueVaccinationOut]:
    del authentication
    rows = await service.due_vaccinations(patient_id=patient_id, within_days=within_days)
    return [DueVaccinationOut(**row) for row in rows]


@vaccination_router.get("/vaccinations/certificate/{patient_id}")
async def vaccination_certificate(
    patient_id: str,
    request: Request,
    authentication: Authentication = Depends(require_permission("vaccination.read")),
    service: MaternalService = Depends(get_maternal_service),
) -> Response:
    data, certificate_id = await service.certificate(
        actor=_actor(request, authentication), patient_id=patient_id
    )
    return Response(
        content=data,
        media_type="application/pdf",
        headers={
            "Content-Disposition": (
                f'attachment; filename="certificato-vaccinale-{patient_id}.pdf"'
            ),
            "X-Certificate-ID": certificate_id,
        },
    )
