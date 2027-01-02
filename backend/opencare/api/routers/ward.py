# SPDX-License-Identifier: AGPL-3.0-or-later
"""Endpoint della degenza, del blocco operatorio esteso, della terapia intensiva e social."""

from __future__ import annotations

import json
from datetime import date

from fastapi import APIRouter, Depends, Query, Request, status

from opencare.api.deps import (
    client_info,
    get_authentication,
    get_ward_service,
    request_id,
    require_permission,
)
from opencare.schemas.ward import (
    BulletinPostOut,
    BulletinPostRequest,
    ChatMessageOut,
    ChatPostRequest,
    ConsultationOut,
    ConsultationRequest,
    ConsultationRespondRequest,
    DashboardWidgetsOut,
    DashboardWidgetsRequest,
    DischargeSuggestionsOut,
    FluidBalanceOut,
    FluidBalancePageOut,
    FluidBalanceRequest,
    IcuPatientOut,
    PatientQrOut,
    QualityOut,
    ScoreOut,
    ScoreRequest,
    SurgeryFluidOut,
    SurgeryFluidRequest,
    SurgeryFluidsPageOut,
    SurgeryItemCountOut,
    SurgeryItemCountRequest,
    SurgeryMaterialOut,
    SurgeryMaterialRequest,
    SurgeryMedicationOut,
    SurgeryMedicationRequest,
    SurgeryObservationOut,
    SurgeryObservationRequest,
    TherapyAdministerRequest,
    TherapyAdministrationOut,
    TherapyPrescriptionOut,
    TherapyPrescriptionRequest,
    TherapyScheduleSlotOut,
    TherapyTimesOut,
    TherapyTimesRequest,
)
from opencare.services.auth import Authentication
from opencare.services.ward import WardService

router = APIRouter(tags=["ward"])


def _actor(request: Request, authentication: Authentication):
    ip, user_agent = client_info(request)
    return authentication.actor(ip=ip, user_agent=user_agent, request_id=request_id(request))


def _consultation(row) -> ConsultationOut:
    return ConsultationOut(
        id=row.id,
        admission_id=row.admission_id,
        specialty=row.specialty,
        reason=row.reason_enc,
        status=row.status,
        request_notes=row.request_notes_enc,
        response=row.response_enc,
        requested_by=row.requested_by,
        requested_at=row.requested_at,
        responded_by=row.responded_by,
        responded_at=row.responded_at,
    )


def _prescription(row) -> TherapyPrescriptionOut:
    return TherapyPrescriptionOut(
        id=row.id,
        admission_id=row.admission_id,
        drug_name=row.drug_name_enc,
        dose=row.dose,
        route=row.route,
        frequency=row.frequency,
        schedule_times=[part for part in row.schedule_times.split(",") if part],
        start_at=row.start_at,
        end_at=row.end_at,
        active=row.active,
        notes=row.notes_enc,
        prescribed_by=row.prescribed_by,
    )


def _administration(row) -> TherapyAdministrationOut:
    return TherapyAdministrationOut(
        id=row.id,
        prescription_id=row.prescription_id,
        admission_id=row.admission_id,
        scheduled_for=row.scheduled_for,
        status=row.status,
        administered_at=row.administered_at,
        administered_by=row.administered_by,
        notes=row.notes_enc,
    )


def _fluid(row) -> FluidBalanceOut:
    return FluidBalanceOut(
        id=row.id,
        admission_id=row.admission_id,
        recorded_at=row.recorded_at,
        intake_oral_ml=row.intake_oral_ml,
        intake_iv_ml=row.intake_iv_ml,
        intake_other_ml=row.intake_other_ml,
        output_urine_ml=row.output_urine_ml,
        output_drain_ml=row.output_drain_ml,
        output_other_ml=row.output_other_ml,
        notes=row.notes_enc,
        recorded_by=row.recorded_by,
    )


def _score(row) -> ScoreOut:
    try:
        inputs = json.loads(row.inputs_enc or "{}")
    except ValueError:
        inputs = {}
    try:
        components = json.loads(row.components_enc or "{}")
    except ValueError:
        components = {}
    return ScoreOut(
        id=row.id,
        admission_id=row.admission_id,
        kind=row.kind,
        total=row.total,
        inputs=inputs if isinstance(inputs, dict) else {},
        components=components if isinstance(components, dict) else {},
        recorded_at=row.recorded_at,
        recorded_by=row.recorded_by,
    )


def _surgery_observation(row) -> SurgeryObservationOut:
    try:
        values = json.loads(row.values_json_enc or "{}")
    except ValueError:
        values = {}
    return SurgeryObservationOut(
        id=row.id,
        procedure_id=row.procedure_id,
        measured_at=row.measured_at,
        news2_score=row.news2_score,
        values=values if isinstance(values, dict) else {},
    )


def _surgery_medication(row) -> SurgeryMedicationOut:
    return SurgeryMedicationOut(
        id=row.id,
        procedure_id=row.procedure_id,
        drug_name=row.drug_name_enc,
        dose=row.dose,
        route=row.route,
        administered_at=row.administered_at,
    )


def _surgery_fluid(row) -> SurgeryFluidOut:
    return SurgeryFluidOut(
        id=row.id,
        procedure_id=row.procedure_id,
        recorded_at=row.recorded_at,
        intake_ml=row.intake_ml,
        output_ml=row.output_ml,
        notes=row.notes_enc,
    )


def _surgery_item_count(row) -> SurgeryItemCountOut:
    return SurgeryItemCountOut(
        id=row.id,
        procedure_id=row.procedure_id,
        kind=row.kind,
        item_name=row.item_name_enc,
        initial_count=row.initial_count,
        final_count=row.final_count,
        correct=row.correct,
        notes=row.notes_enc,
        recorded_by=row.recorded_by,
        created_at=row.created_at,
    )


# -- consulenze in reparto ---------------------------------------------------
@router.get("/adt/admissions/{admission_id}/consultations", response_model=list[ConsultationOut])
async def list_consultations(
    admission_id: str,
    authentication: Authentication = Depends(require_permission("adt.read")),
    service: WardService = Depends(get_ward_service),
) -> list[ConsultationOut]:
    del authentication
    return [_consultation(row) for row in await service.consultations(admission_id)]


@router.post(
    "/adt/admissions/{admission_id}/consultations",
    response_model=ConsultationOut,
    status_code=status.HTTP_201_CREATED,
)
async def request_consultation(
    admission_id: str,
    payload: ConsultationRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("adt.clinical.record")),
    service: WardService = Depends(get_ward_service),
) -> ConsultationOut:
    row = await service.request_consultation(
        actor=_actor(request, authentication),
        admission_id=admission_id,
        data=payload.model_dump(),
    )
    return _consultation(row)


@router.post(
    "/adt/admissions/{admission_id}/consultations/{consultation_id}/respond",
    response_model=ConsultationOut,
)
async def respond_consultation(
    admission_id: str,
    consultation_id: str,
    payload: ConsultationRespondRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("adt.clinical.record")),
    service: WardService = Depends(get_ward_service),
) -> ConsultationOut:
    row = await service.respond_consultation(
        actor=_actor(request, authentication),
        admission_id=admission_id,
        consultation_id=consultation_id,
        data=payload.model_dump(),
    )
    return _consultation(row)


# -- Scheda Unica di Terapia -------------------------------------------------
@router.get("/adt/therapy/times", response_model=TherapyTimesOut)
async def therapy_times(
    request: Request,
    authentication: Authentication = Depends(require_permission("adt.read")),
    service: WardService = Depends(get_ward_service),
) -> TherapyTimesOut:
    return TherapyTimesOut(times=await service.therapy_times(_actor(request, authentication)))


@router.put("/adt/therapy/times", response_model=TherapyTimesOut)
async def set_therapy_times(
    payload: TherapyTimesRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("admin.config.write")),
    service: WardService = Depends(get_ward_service),
) -> TherapyTimesOut:
    times = await service.set_therapy_times(
        actor=_actor(request, authentication), times=payload.times
    )
    return TherapyTimesOut(times=times)


@router.get(
    "/adt/admissions/{admission_id}/therapy", response_model=list[TherapyPrescriptionOut]
)
async def list_prescriptions(
    admission_id: str,
    authentication: Authentication = Depends(require_permission("adt.read")),
    service: WardService = Depends(get_ward_service),
) -> list[TherapyPrescriptionOut]:
    del authentication
    return [_prescription(row) for row in await service.prescriptions(admission_id)]


@router.post(
    "/adt/admissions/{admission_id}/therapy",
    response_model=TherapyPrescriptionOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_prescription(
    admission_id: str,
    payload: TherapyPrescriptionRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("adt.clinical.record")),
    service: WardService = Depends(get_ward_service),
) -> TherapyPrescriptionOut:
    row = await service.create_prescription(
        actor=_actor(request, authentication),
        admission_id=admission_id,
        data=payload.model_dump(),
    )
    return _prescription(row)


@router.post(
    "/adt/admissions/{admission_id}/therapy/{prescription_id}/stop",
    response_model=TherapyPrescriptionOut,
)
async def stop_prescription(
    admission_id: str,
    prescription_id: str,
    request: Request,
    authentication: Authentication = Depends(require_permission("adt.clinical.record")),
    service: WardService = Depends(get_ward_service),
) -> TherapyPrescriptionOut:
    row = await service.stop_prescription(
        actor=_actor(request, authentication),
        admission_id=admission_id,
        prescription_id=prescription_id,
    )
    return _prescription(row)


@router.get(
    "/adt/admissions/{admission_id}/therapy/schedule",
    response_model=list[TherapyScheduleSlotOut],
)
async def therapy_schedule(
    admission_id: str,
    day: date | None = Query(default=None),
    authentication: Authentication = Depends(require_permission("adt.read")),
    service: WardService = Depends(get_ward_service),
) -> list[TherapyScheduleSlotOut]:
    del authentication
    slots = await service.schedule(admission_id, day=day)
    return [TherapyScheduleSlotOut(**slot) for slot in slots]


@router.post(
    "/adt/admissions/{admission_id}/therapy/{prescription_id}/administrations",
    response_model=TherapyAdministrationOut,
    status_code=status.HTTP_201_CREATED,
)
async def administer_therapy(
    admission_id: str,
    prescription_id: str,
    payload: TherapyAdministerRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("adt.clinical.record")),
    service: WardService = Depends(get_ward_service),
) -> TherapyAdministrationOut:
    row = await service.administer(
        actor=_actor(request, authentication),
        admission_id=admission_id,
        prescription_id=prescription_id,
        data=payload.model_dump(),
    )
    return _administration(row)


# -- bilancio idrico ---------------------------------------------------------
@router.get(
    "/adt/admissions/{admission_id}/fluid-balance", response_model=FluidBalancePageOut
)
async def list_fluid_balance(
    admission_id: str,
    authentication: Authentication = Depends(require_permission("adt.read")),
    service: WardService = Depends(get_ward_service),
) -> FluidBalancePageOut:
    del authentication
    payload = await service.fluid_balances(admission_id)
    return FluidBalancePageOut(
        entries=[_fluid(row) for row in payload["entries"]],
        totals=payload["totals"],
        daily=payload["daily"],
    )


@router.post(
    "/adt/admissions/{admission_id}/fluid-balance",
    response_model=FluidBalanceOut,
    status_code=status.HTTP_201_CREATED,
)
async def add_fluid_balance(
    admission_id: str,
    payload: FluidBalanceRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("adt.clinical.record")),
    service: WardService = Depends(get_ward_service),
) -> FluidBalanceOut:
    row = await service.add_fluid_balance(
        actor=_actor(request, authentication),
        admission_id=admission_id,
        data=payload.model_dump(),
    )
    return _fluid(row)


# -- score -------------------------------------------------------------------
@router.get("/adt/admissions/{admission_id}/scores", response_model=list[ScoreOut])
async def list_scores(
    admission_id: str,
    authentication: Authentication = Depends(require_permission("adt.read")),
    service: WardService = Depends(get_ward_service),
) -> list[ScoreOut]:
    del authentication
    return [_score(row) for row in await service.scores(admission_id)]


@router.post(
    "/adt/admissions/{admission_id}/scores",
    response_model=ScoreOut,
    status_code=status.HTTP_201_CREATED,
)
async def add_score(
    admission_id: str,
    payload: ScoreRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("adt.clinical.record")),
    service: WardService = Depends(get_ward_service),
) -> ScoreOut:
    row = await service.add_score(
        actor=_actor(request, authentication),
        admission_id=admission_id,
        data=payload.model_dump(),
    )
    return _score(row)


# -- qualità e acquisizione dati --------------------------------------------
@router.get("/adt/admissions/{admission_id}/quality", response_model=QualityOut)
async def admission_quality(
    admission_id: str,
    authentication: Authentication = Depends(require_permission("adt.read")),
    service: WardService = Depends(get_ward_service),
) -> QualityOut:
    del authentication
    return QualityOut(**await service.quality(admission_id))


@router.get(
    "/adt/admissions/{admission_id}/discharge-suggestions",
    response_model=DischargeSuggestionsOut,
)
async def discharge_suggestions(
    admission_id: str,
    authentication: Authentication = Depends(require_permission("adt.read")),
    service: WardService = Depends(get_ward_service),
) -> DischargeSuggestionsOut:
    del authentication
    return DischargeSuggestionsOut(**await service.discharge_suggestions(admission_id))


# -- terapia intensiva -------------------------------------------------------
@router.get("/icu/board", response_model=list[IcuPatientOut])
async def icu_board(
    authentication: Authentication = Depends(require_permission("adt.read")),
    service: WardService = Depends(get_ward_service),
) -> list[IcuPatientOut]:
    del authentication
    return [IcuPatientOut(**row) for row in await service.icu_board()]


# -- social e dashboard ------------------------------------------------------
@router.get("/collab/chat", response_model=list[ChatMessageOut])
async def list_chat(
    department_id: str | None = Query(default=None, max_length=26),
    limit: int = Query(default=60, ge=1, le=200),
    authentication: Authentication = Depends(get_authentication),
    service: WardService = Depends(get_ward_service),
) -> list[ChatMessageOut]:
    del authentication
    rows = await service.chat_messages(department_id=department_id, limit=limit)
    return [ChatMessageOut(**row) for row in rows]


@router.post("/collab/chat", response_model=ChatMessageOut, status_code=status.HTTP_201_CREATED)
async def post_chat(
    payload: ChatPostRequest,
    request: Request,
    authentication: Authentication = Depends(get_authentication),
    service: WardService = Depends(get_ward_service),
) -> ChatMessageOut:
    row = await service.post_chat(actor=_actor(request, authentication), data=payload.model_dump())
    return ChatMessageOut(**row)


@router.get("/collab/bulletin", response_model=list[BulletinPostOut])
async def list_bulletin(
    limit: int = Query(default=50, ge=1, le=200),
    authentication: Authentication = Depends(get_authentication),
    service: WardService = Depends(get_ward_service),
) -> list[BulletinPostOut]:
    del authentication
    return [BulletinPostOut(**row) for row in await service.bulletin_posts(limit=limit)]


@router.post(
    "/collab/bulletin", response_model=BulletinPostOut, status_code=status.HTTP_201_CREATED
)
async def create_bulletin(
    payload: BulletinPostRequest,
    request: Request,
    authentication: Authentication = Depends(get_authentication),
    service: WardService = Depends(get_ward_service),
) -> BulletinPostOut:
    row = await service.create_bulletin_post(
        actor=_actor(request, authentication), data=payload.model_dump()
    )
    return BulletinPostOut(**row)


@router.delete("/collab/bulletin/{post_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_bulletin(
    post_id: str,
    request: Request,
    authentication: Authentication = Depends(get_authentication),
    service: WardService = Depends(get_ward_service),
) -> None:
    await service.delete_bulletin_post(actor=_actor(request, authentication), post_id=post_id)


@router.get("/me/dashboard", response_model=DashboardWidgetsOut)
async def get_dashboard_widgets(
    request: Request,
    authentication: Authentication = Depends(get_authentication),
    service: WardService = Depends(get_ward_service),
) -> DashboardWidgetsOut:
    return DashboardWidgetsOut(
        **(await service.dashboard_preferences(_actor(request, authentication)))
    )


@router.put("/me/dashboard", response_model=DashboardWidgetsOut)
async def set_dashboard_widgets(
    payload: DashboardWidgetsRequest,
    request: Request,
    authentication: Authentication = Depends(get_authentication),
    service: WardService = Depends(get_ward_service),
) -> DashboardWidgetsOut:
    return DashboardWidgetsOut(
        **(
            await service.set_dashboard_preferences(
                actor=_actor(request, authentication), data=payload.model_dump()
            )
        )
    )


# -- QR code paziente (cartella e braccialetto) ------------------------------
@router.get("/patients/{patient_id}/qr", response_model=PatientQrOut)
async def patient_qr(
    patient_id: str,
    authentication: Authentication = Depends(require_permission("patient.read")),
    service: WardService = Depends(get_ward_service),
) -> PatientQrOut:
    del authentication
    return PatientQrOut(**await service.patient_qr(patient_id))


# -- blocco operatorio esteso ------------------------------------------------
@router.get(
    "/surgery/procedures/{procedure_id}/observations",
    response_model=list[SurgeryObservationOut],
)
async def list_surgery_observations(
    procedure_id: str,
    authentication: Authentication = Depends(require_permission("surgery.read")),
    service: WardService = Depends(get_ward_service),
) -> list[SurgeryObservationOut]:
    del authentication
    return [_surgery_observation(row) for row in await service.surgery_observations(procedure_id)]


@router.post(
    "/surgery/procedures/{procedure_id}/observations",
    response_model=SurgeryObservationOut,
    status_code=status.HTTP_201_CREATED,
)
async def add_surgery_observation(
    procedure_id: str,
    payload: SurgeryObservationRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("surgery.record")),
    service: WardService = Depends(get_ward_service),
) -> SurgeryObservationOut:
    row = await service.add_surgery_observation(
        actor=_actor(request, authentication), procedure_id=procedure_id, data=payload.model_dump()
    )
    return _surgery_observation(row)


@router.get(
    "/surgery/procedures/{procedure_id}/medications",
    response_model=list[SurgeryMedicationOut],
)
async def list_surgery_medications(
    procedure_id: str,
    authentication: Authentication = Depends(require_permission("surgery.read")),
    service: WardService = Depends(get_ward_service),
) -> list[SurgeryMedicationOut]:
    del authentication
    return [_surgery_medication(row) for row in await service.surgery_medications(procedure_id)]


@router.post(
    "/surgery/procedures/{procedure_id}/medications",
    response_model=SurgeryMedicationOut,
    status_code=status.HTTP_201_CREATED,
)
async def add_surgery_medication(
    procedure_id: str,
    payload: SurgeryMedicationRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("surgery.record")),
    service: WardService = Depends(get_ward_service),
) -> SurgeryMedicationOut:
    row = await service.add_surgery_medication(
        actor=_actor(request, authentication), procedure_id=procedure_id, data=payload.model_dump()
    )
    return _surgery_medication(row)


@router.get(
    "/surgery/procedures/{procedure_id}/fluids", response_model=SurgeryFluidsPageOut
)
async def list_surgery_fluids(
    procedure_id: str,
    authentication: Authentication = Depends(require_permission("surgery.read")),
    service: WardService = Depends(get_ward_service),
) -> SurgeryFluidsPageOut:
    del authentication
    payload = await service.surgery_fluids(procedure_id)
    return SurgeryFluidsPageOut(
        entries=[_surgery_fluid(row) for row in payload["entries"]],
        totals=payload["totals"],
    )


@router.post(
    "/surgery/procedures/{procedure_id}/fluids",
    response_model=SurgeryFluidOut,
    status_code=status.HTTP_201_CREATED,
)
async def add_surgery_fluid(
    procedure_id: str,
    payload: SurgeryFluidRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("surgery.record")),
    service: WardService = Depends(get_ward_service),
) -> SurgeryFluidOut:
    row = await service.add_surgery_fluid(
        actor=_actor(request, authentication), procedure_id=procedure_id, data=payload.model_dump()
    )
    return _surgery_fluid(row)


@router.get(
    "/surgery/procedures/{procedure_id}/materials", response_model=list[SurgeryMaterialOut]
)
async def list_surgery_materials(
    procedure_id: str,
    authentication: Authentication = Depends(require_permission("surgery.read")),
    service: WardService = Depends(get_ward_service),
) -> list[SurgeryMaterialOut]:
    del authentication
    return [SurgeryMaterialOut(**row) for row in await service.surgery_materials(procedure_id)]


@router.post(
    "/surgery/procedures/{procedure_id}/materials",
    response_model=SurgeryMaterialOut,
    status_code=status.HTTP_201_CREATED,
)
async def add_surgery_material(
    procedure_id: str,
    payload: SurgeryMaterialRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("surgery.record")),
    service: WardService = Depends(get_ward_service),
) -> SurgeryMaterialOut:
    row = await service.add_surgery_material(
        actor=_actor(request, authentication), procedure_id=procedure_id, data=payload.model_dump()
    )
    return SurgeryMaterialOut(**row)


@router.get(
    "/surgery/procedures/{procedure_id}/item-counts",
    response_model=list[SurgeryItemCountOut],
)
async def list_surgery_item_counts(
    procedure_id: str,
    authentication: Authentication = Depends(require_permission("surgery.read")),
    service: WardService = Depends(get_ward_service),
) -> list[SurgeryItemCountOut]:
    del authentication
    return [
        _surgery_item_count(row) for row in await service.surgery_item_counts(procedure_id)
    ]


@router.post(
    "/surgery/procedures/{procedure_id}/item-counts",
    response_model=SurgeryItemCountOut,
    status_code=status.HTTP_201_CREATED,
)
async def add_surgery_item_count(
    procedure_id: str,
    payload: SurgeryItemCountRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("surgery.record")),
    service: WardService = Depends(get_ward_service),
) -> SurgeryItemCountOut:
    row = await service.add_surgery_item_count(
        actor=_actor(request, authentication), procedure_id=procedure_id, data=payload.model_dump()
    )
    return _surgery_item_count(row)


__all__ = ["router"]
