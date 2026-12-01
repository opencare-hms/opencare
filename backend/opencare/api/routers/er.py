# SPDX-License-Identifier: AGPL-3.0-or-later
"""Endpoint /er (docs/04-api.md §5)."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Header, Query, Request, Response, status

from opencare.api.deps import client_info, get_er_service, request_id, require_permission
from opencare.schemas.adt import ObservationOut, to_observation
from opencare.schemas.common import Page
from opencare.schemas.er import (
    AccessCreateRequest,
    AccessDetailOut,
    AccessPatchRequest,
    AccessSummaryOut,
    AnonymousAccessRequest,
    AssignmentRequest,
    BoardOut,
    ClosureOut,
    ClosureRequest,
    ConsultationAnswerRequest,
    ConsultationOut,
    ConsultationRequest,
    FamilyCommunicationOut,
    FamilyCommunicationRequest,
    FastTrackOut,
    MedicationOut,
    MedicationRequest,
    MetricsOut,
    NoteCorrectionRequest,
    NoteCreateRequest,
    NoteOut,
    ObservationRequest,
    OvercrowdingOut,
    ProcedureOut,
    ProcedureRequest,
    SuggestionOut,
    TriageOut,
    TriageRequest,
    to_access_detail,
    to_access_summary,
    to_board,
    to_closure,
    to_consultation,
    to_family_communication,
    to_fast_track,
    to_medication,
    to_metrics,
    to_note,
    to_procedure,
    to_transition,
    to_triage,
    to_triage_code,
    to_triage_rule,
)
from opencare.services.auth import Authentication
from opencare.services.er import ErService

router = APIRouter(prefix="/er", tags=["er"])


def _actor(request: Request, authentication: Authentication):
    ip, user_agent = client_info(request)
    return authentication.actor(ip=ip, user_agent=user_agent, request_id=request_id(request))


@router.post(
    "/accesses", response_model=AccessDetailOut, status_code=status.HTTP_201_CREATED
)
async def create_access(
    payload: AccessCreateRequest,
    request: Request,
    response: Response,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    authentication: Authentication = Depends(require_permission("er.access.create")),
    service: ErService = Depends(get_er_service),
) -> AccessDetailOut:
    detail, reused = await service.create_access(
        actor=_actor(request, authentication),
        data=payload.model_dump(),
        idempotency_key=idempotency_key,
    )
    if reused:
        response.status_code = status.HTTP_200_OK
        response.headers["Idempotent-Replayed"] = "true"
    return to_access_detail(detail)


@router.post(
    "/accesses/anonymous",
    response_model=AccessDetailOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_anonymous_access(
    payload: AnonymousAccessRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("er.access.create")),
    service: ErService = Depends(get_er_service),
) -> AccessDetailOut:
    detail, _ = await service.create_anonymous_access(
        actor=_actor(request, authentication), data=payload.model_dump()
    )
    return to_access_detail(detail)


@router.get("/accesses", response_model=Page[AccessSummaryOut])
async def list_accesses(
    state: str | None = Query(default=None, max_length=24),
    color: str | None = Query(default=None, max_length=16),
    room_id: str | None = Query(default=None, max_length=26),
    open_only: bool = Query(default=False, alias="open"),
    from_ts: datetime | None = Query(default=None, alias="from"),
    to_ts: datetime | None = Query(default=None, alias="to"),
    cursor: str | None = Query(default=None, max_length=26),
    limit: int = Query(default=50, ge=1, le=200),
    authentication: Authentication = Depends(require_permission("er.access.read")),
    service: ErService = Depends(get_er_service),
) -> Page[AccessSummaryOut]:
    rows = await service.list_accesses(
        state=state.upper() if state else None,
        color=color.upper() if color else None,
        room_id=room_id,
        open_only=open_only,
        from_ts=from_ts,
        to_ts=to_ts,
        cursor=cursor,
        limit=limit,
    )
    items = [to_access_summary(row) for row in rows]
    return Page[AccessSummaryOut](
        items=items,
        next_cursor=items[-1].id if len(items) == limit else None,
        has_more=len(items) == limit,
    )


@router.get("/accesses/{access_id}", response_model=AccessDetailOut)
async def access_detail(
    access_id: str,
    request: Request,
    authentication: Authentication = Depends(require_permission("er.access.read")),
    service: ErService = Depends(get_er_service),
) -> AccessDetailOut:
    detail = await service.detail(
        actor=_actor(request, authentication), access_id=access_id
    )
    return to_access_detail(detail)


@router.patch("/accesses/{access_id}", response_model=AccessDetailOut)
async def patch_access(
    access_id: str,
    payload: AccessPatchRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("er.access.update")),
    service: ErService = Depends(get_er_service),
) -> AccessDetailOut:
    detail = await service.patch_access(
        actor=_actor(request, authentication),
        access_id=access_id,
        data=payload.model_dump(exclude_unset=True),
    )
    return to_access_detail(detail)


@router.get("/accesses/{access_id}/triage/history", response_model=list[TriageOut])
async def triage_history(
    access_id: str,
    authentication: Authentication = Depends(require_permission("er.access.read")),
    service: ErService = Depends(get_er_service),
) -> list[TriageOut]:
    return [to_triage(row) for row in await service.triage_history(access_id)]


@router.get(
    "/accesses/{access_id}/triage/suggestion", response_model=SuggestionOut
)
async def triage_suggestion(
    access_id: str,
    systolic_bp: int | None = Query(default=None),
    diastolic_bp: int | None = Query(default=None),
    heart_rate: int | None = Query(default=None),
    respiratory_rate: int | None = Query(default=None),
    spo2: int | None = Query(default=None),
    temperature: float | None = Query(default=None),
    glucose: int | None = Query(default=None),
    pain_nrs: int | None = Query(default=None),
    gcs_total: int | None = Query(default=None),
    on_oxygen: bool = Query(default=False),
    consciousness: str | None = Query(default=None),
    pregnant: bool = Query(default=False),
    trauma: bool = Query(default=False),
    authentication: Authentication = Depends(require_permission("er.triage.create")),
    service: ErService = Depends(get_er_service),
) -> SuggestionOut:
    suggestion = await service.suggest(
        access_id=access_id,
        data={
            "systolic_bp": systolic_bp,
            "diastolic_bp": diastolic_bp,
            "heart_rate": heart_rate,
            "respiratory_rate": respiratory_rate,
            "spo2": spo2,
            "temperature": temperature,
            "glucose": glucose,
            "pain_nrs": pain_nrs,
            "gcs_total": gcs_total,
            "on_oxygen": on_oxygen,
            "consciousness": consciousness,
            "pregnant": pregnant,
            "trauma": trauma,
        },
    )
    return SuggestionOut(
        code=suggestion.code,
        score=suggestion.score,
        matched_rules=list(suggestion.matched_rules),
        explanations=list(suggestion.explanations),
    )


@router.post(
    "/accesses/{access_id}/triage",
    response_model=TriageOut,
    status_code=status.HTTP_201_CREATED,
)
async def record_triage(
    access_id: str,
    payload: TriageRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("er.triage.create")),
    service: ErService = Depends(get_er_service),
) -> TriageOut:
    row = await service.triage(
        actor=_actor(request, authentication),
        access_id=access_id,
        data=payload.model_dump(),
    )
    return to_triage(row)


@router.post(
    "/accesses/{access_id}/retriage",
    response_model=TriageOut,
    status_code=status.HTTP_201_CREATED,
)
async def record_retriage(
    access_id: str,
    payload: TriageRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("er.triage.create")),
    service: ErService = Depends(get_er_service),
) -> TriageOut:
    row = await service.retriage(
        actor=_actor(request, authentication),
        access_id=access_id,
        data=payload.model_dump(),
    )
    return to_triage(row)


@router.post("/accesses/{access_id}/transitions", response_model=AccessDetailOut)
async def transition(
    access_id: str,
    payload: dict,
    request: Request,
    authentication: Authentication = Depends(require_permission("er.access.read")),
    service: ErService = Depends(get_er_service),
) -> AccessDetailOut:
    detail = await service.transition(
        actor=_actor(request, authentication),
        access_id=access_id,
        data=payload,
        permissions=set(authentication.permissions),
    )
    return to_access_detail(detail)


@router.get(
    "/accesses/{access_id}/state-history", response_model=list[dict]
)
async def state_history(
    access_id: str,
    authentication: Authentication = Depends(require_permission("er.access.read")),
    service: ErService = Depends(get_er_service),
) -> list[dict]:
    return [to_transition(row).model_dump() for row in await service.state_history(access_id)]


@router.post("/accesses/{access_id}/assign", response_model=AccessDetailOut)
async def assign(
    access_id: str,
    payload: AssignmentRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("er.access.assign")),
    service: ErService = Depends(get_er_service),
) -> AccessDetailOut:
    detail = await service.assign(
        actor=_actor(request, authentication),
        access_id=access_id,
        data=payload.model_dump(),
    )
    return to_access_detail(detail)


@router.post(
    "/accesses/{access_id}/notes",
    response_model=NoteOut,
    status_code=status.HTTP_201_CREATED,
)
async def add_note(
    access_id: str,
    payload: NoteCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("er.clinical.record")),
    service: ErService = Depends(get_er_service),
) -> NoteOut:
    row = await service.add_note(
        actor=_actor(request, authentication),
        access_id=access_id,
        data=payload.model_dump(),
    )
    return to_note(row)


@router.get("/accesses/{access_id}/notes", response_model=list[NoteOut])
async def list_notes(
    access_id: str,
    request: Request,
    authentication: Authentication = Depends(require_permission("er.access.read")),
    service: ErService = Depends(get_er_service),
) -> list[NoteOut]:
    rows = await service.list_notes(
        actor=_actor(request, authentication), access_id=access_id
    )
    return [to_note(row) for row in rows]


@router.post(
    "/accesses/{access_id}/notes/{note_id}/correction",
    response_model=NoteOut,
    status_code=status.HTTP_201_CREATED,
)
async def correct_note(
    access_id: str,
    note_id: str,
    payload: NoteCorrectionRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("er.clinical.record")),
    service: ErService = Depends(get_er_service),
) -> NoteOut:
    row = await service.correct_note(
        actor=_actor(request, authentication),
        access_id=access_id,
        note_id=note_id,
        body=payload.body,
    )
    return to_note(row)


@router.post(
    "/accesses/{access_id}/observations",
    response_model=ObservationOut,
    status_code=status.HTTP_201_CREATED,
)
async def add_observation(
    access_id: str,
    payload: ObservationRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("er.clinical.record")),
    service: ErService = Depends(get_er_service),
) -> ObservationOut:
    row = await service.add_observation(
        actor=_actor(request, authentication),
        access_id=access_id,
        data=payload.model_dump(),
    )
    return to_observation(row)


@router.post(
    "/accesses/{access_id}/medications",
    response_model=MedicationOut,
    status_code=status.HTTP_201_CREATED,
)
async def add_medication(
    access_id: str,
    payload: MedicationRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("er.clinical.record")),
    service: ErService = Depends(get_er_service),
) -> MedicationOut:
    row = await service.add_medication(
        actor=_actor(request, authentication),
        access_id=access_id,
        data=payload.model_dump(),
    )
    return to_medication(row)


@router.post(
    "/accesses/{access_id}/procedures",
    response_model=ProcedureOut,
    status_code=status.HTTP_201_CREATED,
)
async def add_procedure(
    access_id: str,
    payload: ProcedureRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("er.clinical.record")),
    service: ErService = Depends(get_er_service),
) -> ProcedureOut:
    row = await service.add_procedure(
        actor=_actor(request, authentication),
        access_id=access_id,
        data=payload.model_dump(),
    )
    return to_procedure(row)


@router.get("/accesses/{access_id}/consultations", response_model=list[ConsultationOut])
async def list_consultations(
    access_id: str,
    authentication: Authentication = Depends(require_permission("er.access.read")),
    service: ErService = Depends(get_er_service),
) -> list[ConsultationOut]:
    return [to_consultation(row) for row in await service.consultations(access_id)]


@router.post(
    "/accesses/{access_id}/consultations",
    response_model=ConsultationOut,
    status_code=status.HTTP_201_CREATED,
)
async def request_consultation(
    access_id: str,
    payload: ConsultationRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("er.clinical.record")),
    service: ErService = Depends(get_er_service),
) -> ConsultationOut:
    row = await service.request_consultation(
        actor=_actor(request, authentication),
        access_id=access_id,
        data=payload.model_dump(),
    )
    return to_consultation(row)


@router.patch(
    "/accesses/{access_id}/consultations/{consultation_id}",
    response_model=ConsultationOut,
)
async def answer_consultation(
    access_id: str,
    consultation_id: str,
    payload: ConsultationAnswerRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("er.clinical.record")),
    service: ErService = Depends(get_er_service),
) -> ConsultationOut:
    row = await service.answer_consultation(
        actor=_actor(request, authentication),
        access_id=access_id,
        consultation_id=consultation_id,
        data=payload.model_dump(),
    )
    return to_consultation(row)


@router.post(
    "/accesses/{access_id}/family-communications",
    response_model=FamilyCommunicationOut,
    status_code=status.HTTP_201_CREATED,
)
async def add_family_communication(
    access_id: str,
    payload: FamilyCommunicationRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("er.clinical.record")),
    service: ErService = Depends(get_er_service),
) -> FamilyCommunicationOut:
    row = await service.add_family_communication(
        actor=_actor(request, authentication),
        access_id=access_id,
        data=payload.model_dump(),
    )
    return to_family_communication(row)


@router.post(
    "/accesses/{access_id}/closure",
    response_model=ClosureOut,
    status_code=status.HTTP_201_CREATED,
)
async def close_access(
    access_id: str,
    payload: ClosureRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("er.access.close")),
    service: ErService = Depends(get_er_service),
) -> ClosureOut:
    closure = await service.close_access(
        actor=_actor(request, authentication),
        access_id=access_id,
        data=payload.model_dump(),
        permissions=set(authentication.permissions),
    )
    return to_closure(closure)


@router.get("/accesses/{access_id}/closure", response_model=ClosureOut)
async def get_closure(
    access_id: str,
    authentication: Authentication = Depends(require_permission("er.access.read")),
    service: ErService = Depends(get_er_service),
) -> ClosureOut:
    return to_closure(await service.closure(access_id))


@router.get("/board", response_model=BoardOut)
async def board(
    authentication: Authentication = Depends(require_permission("er.access.read")),
    service: ErService = Depends(get_er_service),
) -> BoardOut:
    return to_board(await service.board())


@router.get("/metrics", response_model=MetricsOut)
async def metrics(
    from_ts: datetime | None = Query(default=None, alias="from"),
    to_ts: datetime | None = Query(default=None, alias="to"),
    authentication: Authentication = Depends(require_permission("er.stats.read")),
    service: ErService = Depends(get_er_service),
) -> MetricsOut:
    return to_metrics(await service.metrics(from_ts=from_ts, to_ts=to_ts))


@router.get("/overcrowding", response_model=OvercrowdingOut)
async def overcrowding(
    authentication: Authentication = Depends(require_permission("er.access.read")),
    service: ErService = Depends(get_er_service),
) -> OvercrowdingOut:
    return OvercrowdingOut(**await service.overcrowding())


@router.get("/register", response_model=list[AccessSummaryOut])
async def register(
    from_ts: datetime | None = Query(default=None, alias="from"),
    to_ts: datetime | None = Query(default=None, alias="to"),
    authentication: Authentication = Depends(require_permission("er.register.read")),
    service: ErService = Depends(get_er_service),
) -> list[AccessSummaryOut]:
    return [
        to_access_summary(row)
        for row in await service.register(from_ts=from_ts, to_ts=to_ts)
    ]


@router.get("/register/export")
async def register_export(
    from_ts: datetime | None = Query(default=None, alias="from"),
    to_ts: datetime | None = Query(default=None, alias="to"),
    authentication: Authentication = Depends(require_permission("er.register.read")),
    service: ErService = Depends(get_er_service),
) -> Response:
    content = await service.register_csv(from_ts=from_ts, to_ts=to_ts)
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="registro-ps.csv"'
        },
    )


@router.get("/triage-codes", response_model=list[dict])
async def triage_codes(
    authentication: Authentication = Depends(require_permission("er.access.read")),
    service: ErService = Depends(get_er_service),
) -> list[dict]:
    return [to_triage_code(row).model_dump() for row in await service.list_triage_codes()]


@router.get("/triage-rules", response_model=list[dict])
async def triage_rules(
    authentication: Authentication = Depends(require_permission("er.access.read")),
    service: ErService = Depends(get_er_service),
) -> list[dict]:
    return [to_triage_rule(row).model_dump() for row in await service.list_triage_rules()]


@router.get("/fast-tracks", response_model=list[FastTrackOut])
async def fast_tracks(
    authentication: Authentication = Depends(require_permission("er.access.read")),
    service: ErService = Depends(get_er_service),
) -> list[FastTrackOut]:
    rows = await service.repo.fast_tracks()
    return [to_fast_track(row) for row in rows]


__all__ = ["router"]
