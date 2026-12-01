# SPDX-License-Identifier: AGPL-3.0-or-later
"""Endpoint di ambulatorio e agenda (docs/04 §10)."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query, Request, status

from opencare.api.deps import (
    client_info,
    get_opd_service,
    request_id,
    require_permission,
)
from opencare.schemas.opd import (
    AgendaItemOut,
    AppointmentCreateRequest,
    AppointmentOut,
    AppointmentUpdateRequest,
    ClinicCreateRequest,
    ClinicOut,
    FollowUpCreateRequest,
    FollowUpOut,
    PrescriptionCreateRequest,
    PrescriptionOut,
    QueueItemOut,
    SlotGenerateRequest,
    SlotOut,
    SlotUpdateRequest,
    VisitCloseRequest,
    VisitCreateRequest,
    VisitOut,
)
from opencare.services.auth import Authentication
from opencare.services.opd import OpdService

router = APIRouter(prefix="/opd", tags=["opd"])


def _actor(request: Request, authentication: Authentication):
    ip, user_agent = client_info(request)
    return authentication.actor(ip=ip, user_agent=user_agent, request_id=request_id(request))


@router.get("/clinics", response_model=list[ClinicOut])
async def list_clinics(
    authentication: Authentication = Depends(require_permission("opd.read")),
    service: OpdService = Depends(get_opd_service),
) -> list[ClinicOut]:
    del authentication
    return [ClinicOut.model_validate(clinic) for clinic in await service.list_clinics()]


@router.post("/clinics", response_model=ClinicOut, status_code=201)
async def create_clinic(
    payload: ClinicCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("admin.config.write")),
    service: OpdService = Depends(get_opd_service),
) -> ClinicOut:
    clinic = await service.create_clinic(
        actor=_actor(request, authentication), data=payload.model_dump()
    )
    return ClinicOut.model_validate(clinic)


@router.get("/agenda", response_model=list[AgendaItemOut])
async def agenda(
    day: date = Query(alias="date"),
    clinic_id: str | None = Query(default=None),
    clinician_id: str | None = Query(default=None),
    authentication: Authentication = Depends(require_permission("opd.read")),
    service: OpdService = Depends(get_opd_service),
) -> list[AgendaItemOut]:
    del authentication
    rows = await service.agenda(
        day=day, clinic_id=clinic_id, clinician_id=clinician_id
    )
    return [AgendaItemOut(**row) for row in rows]


@router.post("/slots", response_model=list[SlotOut], status_code=201)
async def generate_slots(
    payload: SlotGenerateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("opd.schedule")),
    service: OpdService = Depends(get_opd_service),
) -> list[SlotOut]:
    slots = await service.generate_slots(
        actor=_actor(request, authentication), data=payload.model_dump()
    )
    return [SlotOut.model_validate(slot) for slot in slots]


@router.patch("/slots/{slot_id}", response_model=SlotOut)
async def update_slot(
    slot_id: str,
    payload: SlotUpdateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("opd.schedule")),
    service: OpdService = Depends(get_opd_service),
) -> SlotOut:
    slot = await service.update_slot(
        actor=_actor(request, authentication),
        slot_id=slot_id,
        data=payload.model_dump(),
    )
    return SlotOut.model_validate(slot)


@router.delete("/slots/{slot_id}", response_model=SlotOut)
async def cancel_slot(
    slot_id: str,
    request: Request,
    authentication: Authentication = Depends(require_permission("opd.schedule")),
    service: OpdService = Depends(get_opd_service),
) -> SlotOut:
    slot = await service.update_slot(
        actor=_actor(request, authentication),
        slot_id=slot_id,
        data={"status": "CANCELLED", "reason": "Slot annullato"},
    )
    return SlotOut.model_validate(slot)


@router.post("/appointments", response_model=AppointmentOut, status_code=201)
async def book_appointment(
    payload: AppointmentCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("opd.book")),
    service: OpdService = Depends(get_opd_service),
) -> AppointmentOut:
    view = await service.book_appointment(
        actor=_actor(request, authentication), data=payload.model_dump()
    )
    return AppointmentOut(**view)


@router.patch("/appointments/{appointment_id}", response_model=AppointmentOut)
async def update_appointment(
    appointment_id: str,
    payload: AppointmentUpdateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("opd.book")),
    service: OpdService = Depends(get_opd_service),
) -> AppointmentOut:
    view = await service.update_appointment(
        actor=_actor(request, authentication),
        appointment_id=appointment_id,
        data=payload.model_dump(exclude_none=True),
    )
    return AppointmentOut(**view)


@router.post("/appointments/{appointment_id}/check-in", response_model=AppointmentOut)
async def check_in(
    appointment_id: str,
    request: Request,
    authentication: Authentication = Depends(require_permission("opd.checkin")),
    service: OpdService = Depends(get_opd_service),
) -> AppointmentOut:
    view = await service.check_in(
        actor=_actor(request, authentication), appointment_id=appointment_id
    )
    return AppointmentOut(**view)


@router.get("/queue", response_model=list[QueueItemOut])
async def queue(
    clinic_id: str | None = Query(default=None),
    day: date | None = Query(default=None, alias="date"),
    authentication: Authentication = Depends(require_permission("opd.read")),
    service: OpdService = Depends(get_opd_service),
) -> list[QueueItemOut]:
    del authentication
    rows = await service.queue(clinic_id=clinic_id, day=day)
    return [QueueItemOut(**row) for row in rows]


@router.post("/visits", response_model=VisitOut, status_code=201)
async def open_visit(
    payload: VisitCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("opd.visit.create")),
    service: OpdService = Depends(get_opd_service),
) -> VisitOut:
    view = await service.open_visit(
        actor=_actor(request, authentication), data=payload.model_dump()
    )
    return VisitOut(**view)


@router.get("/visits/{visit_id}", response_model=VisitOut)
async def visit_detail(
    visit_id: str,
    authentication: Authentication = Depends(require_permission("opd.read")),
    service: OpdService = Depends(get_opd_service),
) -> VisitOut:
    del authentication
    return VisitOut(**await service.visit_detail(visit_id))


@router.post("/visits/{visit_id}/close", response_model=VisitOut)
async def close_visit(
    visit_id: str,
    payload: VisitCloseRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("opd.visit.create")),
    service: OpdService = Depends(get_opd_service),
) -> VisitOut:
    view = await service.close_visit(
        actor=_actor(request, authentication),
        visit_id=visit_id,
        data=payload.model_dump(exclude_none=True),
    )
    return VisitOut(**view)


@router.post(
    "/visits/{visit_id}/prescriptions",
    response_model=PrescriptionOut,
    status_code=status.HTTP_201_CREATED,
)
async def add_prescription(
    visit_id: str,
    payload: PrescriptionCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("opd.prescribe")),
    service: OpdService = Depends(get_opd_service),
) -> PrescriptionOut:
    prescription = await service.add_prescription(
        actor=_actor(request, authentication),
        visit_id=visit_id,
        data=payload.model_dump(),
    )
    return PrescriptionOut.model_validate(prescription)


@router.get(
    "/visits/{visit_id}/prescriptions", response_model=list[PrescriptionOut]
)
async def list_prescriptions(
    visit_id: str,
    authentication: Authentication = Depends(require_permission("opd.read")),
    service: OpdService = Depends(get_opd_service),
) -> list[PrescriptionOut]:
    del authentication
    return [
        PrescriptionOut.model_validate(row)
        for row in await service.prescriptions(visit_id)
    ]


@router.get("/visits/{visit_id}/follow-ups", response_model=list[FollowUpOut])
async def list_follow_ups(
    visit_id: str,
    authentication: Authentication = Depends(require_permission("opd.read")),
    service: OpdService = Depends(get_opd_service),
) -> list[FollowUpOut]:
    del authentication
    rows = await service.follow_ups(visit_id)
    return [
        FollowUpOut(
            id=row.id,
            slot_id=row.slot_id,
            patient_id=row.patient_id,
            clinic_id=row.clinic_id,
            status=row.status,
            follow_up_of_visit_id=row.follow_up_of_visit_id,
        )
        for row in rows
    ]


@router.post(
    "/visits/{visit_id}/follow-ups", response_model=AppointmentOut, status_code=201
)
async def create_follow_up(
    visit_id: str,
    payload: FollowUpCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("opd.book")),
    service: OpdService = Depends(get_opd_service),
) -> AppointmentOut:
    view = await service.create_follow_up(
        actor=_actor(request, authentication),
        visit_id=visit_id,
        data=payload.model_dump(exclude_none=True),
    )
    return AppointmentOut(**view)
