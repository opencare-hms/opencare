# SPDX-License-Identifier: AGPL-3.0-or-later
"""Endpoint /adt (docs/04-api.md §4)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request, status

from opencare.api.deps import (
    client_info,
    get_adt_service,
    request_id,
    require_permission,
)
from opencare.schemas.adt import (
    AdmissionCreateRequest,
    AdmissionDetailOut,
    AdmissionSummaryOut,
    BedBlockRequest,
    BedHistoryOut,
    BedOut2,
    CancelDischargeRequest,
    DepartmentBoardOut,
    DiagnosisCreateRequest,
    DiagnosisOut,
    DischargeRequest,
    DischargeTypeOut,
    HandoverCreateRequest,
    HandoverOut,
    InterventionCreateRequest,
    InterventionOut,
    NoteCreateRequest,
    NoteOut,
    ObservationCreateRequest,
    ObservationOut,
    TransferRequest,
    to_admission_detail,
    to_admission_summary,
    to_bed,
    to_bed_history,
    to_department_board,
    to_diagnosis,
    to_discharge_type,
    to_handover,
    to_intervention,
    to_note,
    to_observation,
)
from opencare.schemas.common import Page
from opencare.services.adt import AdtService
from opencare.services.auth import Authentication

router = APIRouter(prefix="/adt", tags=["adt"])


def _actor(request: Request, authentication: Authentication):
    ip, user_agent = client_info(request)
    return authentication.actor(ip=ip, user_agent=user_agent, request_id=request_id(request))


@router.get("/board", response_model=list[DepartmentBoardOut])
async def bed_board(
    authentication: Authentication = Depends(require_permission("adt.read")),
    service: AdtService = Depends(get_adt_service),
) -> list[DepartmentBoardOut]:
    return [to_department_board(row) for row in await service.board()]


@router.get("/departments/{department_id}/beds", response_model=DepartmentBoardOut)
async def department_beds(
    department_id: str,
    authentication: Authentication = Depends(require_permission("adt.read")),
    service: AdtService = Depends(get_adt_service),
) -> DepartmentBoardOut:
    return to_department_board(await service.department_beds(department_id))


@router.get("/beds/{bed_id}/history", response_model=list[BedHistoryOut])
async def bed_history(
    bed_id: str,
    authentication: Authentication = Depends(require_permission("adt.read")),
    service: AdtService = Depends(get_adt_service),
) -> list[BedHistoryOut]:
    return [to_bed_history(row) for row in await service.bed_history(bed_id)]


@router.post("/beds/{bed_id}/block", response_model=BedOut2)
async def block_bed(
    bed_id: str,
    payload: BedBlockRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("adt.bed.manage")),
    service: AdtService = Depends(get_adt_service),
) -> BedOut2:
    bed = await service.block_bed(
        actor=_actor(request, authentication), bed_id=bed_id, reason=payload.reason
    )
    return to_bed(bed)


@router.delete("/beds/{bed_id}/block", response_model=BedOut2)
async def unblock_bed(
    bed_id: str,
    request: Request,
    authentication: Authentication = Depends(require_permission("adt.bed.manage")),
    service: AdtService = Depends(get_adt_service),
) -> BedOut2:
    bed = await service.unblock_bed(actor=_actor(request, authentication), bed_id=bed_id)
    return to_bed(bed)


@router.get("/discharge-types", response_model=list[DischargeTypeOut])
async def discharge_types(
    authentication: Authentication = Depends(require_permission("adt.read")),
    service: AdtService = Depends(get_adt_service),
) -> list[DischargeTypeOut]:
    return [to_discharge_type(row) for row in await service.list_discharge_types()]


@router.get("/admissions", response_model=Page[AdmissionSummaryOut])
async def list_admissions(
    department_id: str | None = Query(default=None, max_length=26),
    active_only: bool = Query(default=False),
    patient_id: str | None = Query(default=None, max_length=26),
    cursor: str | None = Query(default=None, max_length=26),
    limit: int = Query(default=25, ge=1, le=100),
    authentication: Authentication = Depends(require_permission("adt.read")),
    service: AdtService = Depends(get_adt_service),
) -> Page[AdmissionSummaryOut]:
    rows = await service.list_admissions(
        department_id=department_id,
        active_only=active_only,
        patient_id=patient_id,
        cursor=cursor,
        limit=limit,
    )
    items = [
        to_admission_summary(
            admission,
            encounter,
            patient,
            state="DECEASED"
            if admission.discharge_outcome == "DECEASED"
            else ("ACTIVE" if admission.discharged_at is None else "DISCHARGED"),
            bed=bed,
            department_name=department_name,
        )
        for admission, encounter, patient, bed, department_name in rows
    ]
    return Page[AdmissionSummaryOut](
        items=items,
        next_cursor=items[-1].id if len(items) == limit else None,
        has_more=len(items) == limit,
    )


@router.post("/admissions", response_model=AdmissionDetailOut, status_code=status.HTTP_201_CREATED)
async def create_admission(
    payload: AdmissionCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("adt.admission.create")),
    service: AdtService = Depends(get_adt_service),
) -> AdmissionDetailOut:
    detail = await service.create_admission(
        actor=_actor(request, authentication), data=payload.model_dump()
    )
    return to_admission_detail(detail)


@router.get("/admissions/{admission_id}", response_model=AdmissionDetailOut)
async def admission_detail(
    admission_id: str,
    request: Request,
    authentication: Authentication = Depends(require_permission("adt.read")),
    service: AdtService = Depends(get_adt_service),
) -> AdmissionDetailOut:
    detail = await service.detail(actor=_actor(request, authentication), admission_id=admission_id)
    return to_admission_detail(detail)


@router.post("/admissions/{admission_id}/transfer", response_model=AdmissionDetailOut)
async def transfer_admission(
    admission_id: str,
    payload: TransferRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("adt.transfer")),
    service: AdtService = Depends(get_adt_service),
) -> AdmissionDetailOut:
    detail = await service.transfer(
        actor=_actor(request, authentication),
        admission_id=admission_id,
        data=payload.model_dump(),
    )
    return to_admission_detail(detail)


@router.post("/admissions/{admission_id}/discharge", response_model=AdmissionDetailOut)
async def discharge_admission(
    admission_id: str,
    payload: DischargeRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("adt.admission.discharge")),
    service: AdtService = Depends(get_adt_service),
) -> AdmissionDetailOut:
    detail = await service.discharge(
        actor=_actor(request, authentication),
        admission_id=admission_id,
        data=payload.model_dump(),
    )
    return to_admission_detail(detail)


@router.post("/admissions/{admission_id}/discharge/cancel", response_model=AdmissionDetailOut)
async def cancel_discharge(
    admission_id: str,
    payload: CancelDischargeRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("adt.admission.discharge")),
    service: AdtService = Depends(get_adt_service),
) -> AdmissionDetailOut:
    detail = await service.cancel_discharge(
        actor=_actor(request, authentication),
        admission_id=admission_id,
        reason=payload.reason,
    )
    return to_admission_detail(detail)


@router.get("/admissions/{admission_id}/diagnoses", response_model=list[DiagnosisOut])
async def list_diagnoses(
    admission_id: str,
    authentication: Authentication = Depends(require_permission("adt.read")),
    service: AdtService = Depends(get_adt_service),
) -> list[DiagnosisOut]:
    return [to_diagnosis(row) for row in await service.list_diagnoses(admission_id)]


@router.post(
    "/admissions/{admission_id}/diagnoses",
    response_model=DiagnosisOut,
    status_code=status.HTTP_201_CREATED,
)
async def add_diagnosis(
    admission_id: str,
    payload: DiagnosisCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("adt.clinical.record")),
    service: AdtService = Depends(get_adt_service),
) -> DiagnosisOut:
    row = await service.add_diagnosis(
        actor=_actor(request, authentication),
        admission_id=admission_id,
        data=payload.model_dump(),
    )
    return to_diagnosis(row)


@router.get("/admissions/{admission_id}/interventions", response_model=list[InterventionOut])
async def list_interventions(
    admission_id: str,
    authentication: Authentication = Depends(require_permission("adt.read")),
    service: AdtService = Depends(get_adt_service),
) -> list[InterventionOut]:
    return [to_intervention(row) for row in await service.list_interventions(admission_id)]


@router.post(
    "/admissions/{admission_id}/interventions",
    response_model=InterventionOut,
    status_code=status.HTTP_201_CREATED,
)
async def add_intervention(
    admission_id: str,
    payload: InterventionCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("adt.clinical.record")),
    service: AdtService = Depends(get_adt_service),
) -> InterventionOut:
    row = await service.add_intervention(
        actor=_actor(request, authentication),
        admission_id=admission_id,
        data=payload.model_dump(),
    )
    return to_intervention(row)


@router.get("/admissions/{admission_id}/notes", response_model=list[NoteOut])
async def list_notes(
    admission_id: str,
    request: Request,
    limit: int = Query(default=100, ge=1, le=200),
    authentication: Authentication = Depends(require_permission("adt.read")),
    service: AdtService = Depends(get_adt_service),
) -> list[NoteOut]:
    rows = await service.list_notes(
        actor=_actor(request, authentication), admission_id=admission_id, limit=limit
    )
    return [to_note(row) for row in rows]


@router.post(
    "/admissions/{admission_id}/notes",
    response_model=NoteOut,
    status_code=status.HTTP_201_CREATED,
)
async def add_note(
    admission_id: str,
    payload: NoteCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("adt.clinical.record")),
    service: AdtService = Depends(get_adt_service),
) -> NoteOut:
    row = await service.add_note(
        actor=_actor(request, authentication),
        admission_id=admission_id,
        data=payload.model_dump(),
    )
    return to_note(row)


@router.get("/admissions/{admission_id}/observations", response_model=list[ObservationOut])
async def list_observations(
    admission_id: str,
    limit: int = Query(default=100, ge=1, le=200),
    authentication: Authentication = Depends(require_permission("adt.read")),
    service: AdtService = Depends(get_adt_service),
) -> list[ObservationOut]:
    rows = await service.list_observations(admission_id, limit=limit)
    return [to_observation(row) for row in rows]


@router.post(
    "/admissions/{admission_id}/observations",
    response_model=ObservationOut,
    status_code=status.HTTP_201_CREATED,
)
async def add_observation(
    admission_id: str,
    payload: ObservationCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("adt.clinical.record")),
    service: AdtService = Depends(get_adt_service),
) -> ObservationOut:
    row = await service.add_observation(
        actor=_actor(request, authentication),
        admission_id=admission_id,
        data=payload.model_dump(),
    )
    return to_observation(row)


@router.get("/admissions/{admission_id}/handovers", response_model=list[HandoverOut])
async def list_handovers(
    admission_id: str,
    limit: int = Query(default=100, ge=1, le=200),
    authentication: Authentication = Depends(require_permission("adt.read")),
    service: AdtService = Depends(get_adt_service),
) -> list[HandoverOut]:
    rows = await service.list_handovers(admission_id, limit=limit)
    return [to_handover(row) for row in rows]


@router.post(
    "/admissions/{admission_id}/handovers",
    response_model=HandoverOut,
    status_code=status.HTTP_201_CREATED,
)
async def add_handover(
    admission_id: str,
    payload: HandoverCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("adt.nursing.record")),
    service: AdtService = Depends(get_adt_service),
) -> HandoverOut:
    row = await service.add_handover(
        actor=_actor(request, authentication),
        admission_id=admission_id,
        data=payload.model_dump(),
    )
    return to_handover(row)


__all__ = ["router"]
