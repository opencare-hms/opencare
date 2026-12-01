# SPDX-License-Identifier: AGPL-3.0-or-later
"""Endpoint /patients (docs/04-api.md §3)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Header, Query, Request, Response, status

from opencare.api.deps import (
    client_info,
    get_patient_service,
    request_id,
    require_permission,
)
from opencare.core.errors import AppError
from opencare.schemas.common import Page
from opencare.schemas.patients import (
    AlertCreateRequest,
    AlertOut,
    AnonymizeRequest,
    ConfirmIdentityRequest,
    ConsentCreateRequest,
    ConsentOut,
    DuplicateOut,
    IdentifierCreateRequest,
    IdentifierOut,
    MergeOut,
    MergePreviewOut,
    MergePreviewRequest,
    MergeRequest,
    MergeUndoRequest,
    NextOfKinOut,
    PatientCreateRequest,
    PatientDetailOut,
    PatientSummaryOut,
    PatientUpdateRequest,
    ProvisionalCreateRequest,
    StatusHistoryOut,
    StatusOut,
    StatusOverrideRequest,
    VoidRequest,
    to_alert,
    to_consent,
    to_detail,
    to_duplicate,
    to_identifier,
    to_merge,
    to_next_of_kin,
    to_status,
    to_status_history,
    to_summary,
)
from opencare.search.patient_search import PatientSearchQuery
from opencare.services.auth import Authentication
from opencare.services.patients import PatientService

router = APIRouter(prefix="/patients", tags=["patients"])


def _actor(request: Request, authentication: Authentication):
    ip, user_agent = client_info(request)
    return authentication.actor(
        ip=ip, user_agent=user_agent, request_id=request_id(request)
    )


def _etag(patient_id: str, version: int) -> str:
    return f'"{patient_id}-{version}"'


def _version_from_header(if_match: str | None) -> int:
    if not if_match:
        raise AppError(412, "patient.precondition_required")
    cleaned = if_match.strip()
    if cleaned.startswith("W/"):
        cleaned = cleaned[2:]
    cleaned = cleaned.strip('"')
    candidate = cleaned.rsplit("-", 1)[-1]
    if not candidate.isdigit():
        raise AppError(412, "patient.version_mismatch", {"expected": if_match})
    return int(candidate)


@router.get("", response_model=Page[PatientSummaryOut])
async def search_patients(
    request: Request,
    q: str | None = Query(default=None, max_length=120),
    sex: str | None = Query(default=None, max_length=1),
    birth_year: int | None = Query(default=None, ge=1850, le=2200),
    patient_status: str | None = Query(default=None, alias="status", max_length=16),
    include_merged: bool = Query(default=False),
    cursor: str | None = Query(default=None, max_length=26),
    limit: int = Query(default=25, ge=1, le=100),
    authentication: Authentication = Depends(require_permission("patient.read")),
    service: PatientService = Depends(get_patient_service),
) -> Page[PatientSummaryOut]:
    result = await service.search(
        actor=_actor(request, authentication),
        query=PatientSearchQuery(
            q=q,
            sex=sex.upper() if sex else None,
            birth_year=birth_year,
            status=patient_status.upper() if patient_status else None,
            include_merged=include_merged,
            cursor=cursor,
            limit=limit,
        ),
    )
    items = [to_summary(patient) for patient in result.items]
    return Page[PatientSummaryOut](
        items=items,
        next_cursor=items[-1].id if result.has_more and items else None,
        has_more=result.has_more,
    )


@router.post(
    "", response_model=PatientDetailOut, status_code=status.HTTP_201_CREATED
)
async def create_patient(
    payload: PatientCreateRequest,
    request: Request,
    response: Response,
    force: bool = Query(default=False),
    authentication: Authentication = Depends(require_permission("patient.create")),
    service: PatientService = Depends(get_patient_service),
) -> PatientDetailOut:
    patient = await service.create(
        actor=_actor(request, authentication),
        data=payload.model_dump(),
        force=force,
    )
    detail = await service.detail(
        actor=_actor(request, authentication), patient_id=patient.id
    )
    response.headers["ETag"] = _etag(patient.id, patient.version)
    return to_detail(detail)


@router.post(
    "/provisional",
    response_model=PatientSummaryOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_provisional(
    payload: ProvisionalCreateRequest,
    request: Request,
    authentication: Authentication = Depends(
        require_permission("patient.create_provisional")
    ),
    service: PatientService = Depends(get_patient_service),
) -> PatientSummaryOut:
    patient = await service.create_provisional(
        actor=_actor(request, authentication), data=payload.model_dump()
    )
    return to_summary(patient)


@router.get("/duplicates", response_model=list[DuplicateOut])
async def list_duplicates(
    request: Request,
    patient_id: str = Query(min_length=26, max_length=26),
    limit: int = Query(default=20, ge=1, le=100),
    authentication: Authentication = Depends(require_permission("patient.merge.read")),
    service: PatientService = Depends(get_patient_service),
) -> list[DuplicateOut]:
    candidates = await service.duplicates(
        actor=_actor(request, authentication), patient_id=patient_id, limit=limit
    )
    return [to_duplicate(candidate) for candidate in candidates]


@router.post("/merge/preview", response_model=MergePreviewOut)
async def merge_preview(
    payload: MergePreviewRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("patient.merge.read")),
    service: PatientService = Depends(get_patient_service),
) -> MergePreviewOut:
    preview = await service.merge_preview(
        actor=_actor(request, authentication),
        source_id=payload.source_id,
        target_id=payload.target_id,
    )
    return MergePreviewOut(
        source_id=preview.source.id,
        target_id=preview.target.id,
        score=preview.score,
        reasons=list(preview.reasons),
        counts=preview.counts,
        confirm_token=preview.confirm_token,
    )


@router.post("/merge", response_model=MergeOut, status_code=status.HTTP_201_CREATED)
async def merge_patients(
    payload: MergeRequest,
    request: Request,
    authentication: Authentication = Depends(
        require_permission("patient.merge.execute")
    ),
    service: PatientService = Depends(get_patient_service),
) -> MergeOut:
    merge = await service.merge(
        actor=_actor(request, authentication),
        source_id=payload.source_id,
        target_id=payload.target_id,
        reason=payload.reason,
        confirm_token=payload.confirm_token,
    )
    return to_merge(merge)


@router.post("/merge/{merge_id}/undo", response_model=MergeOut)
async def undo_merge(
    merge_id: str,
    payload: MergeUndoRequest,
    request: Request,
    authentication: Authentication = Depends(
        require_permission("patient.merge.execute")
    ),
    service: PatientService = Depends(get_patient_service),
) -> MergeOut:
    merge = await service.undo_merge(
        actor=_actor(request, authentication),
        merge_id=merge_id,
        reason=payload.reason,
    )
    return to_merge(merge)


@router.get("/{patient_id}", response_model=PatientDetailOut)
async def get_patient(
    patient_id: str,
    request: Request,
    response: Response,
    authentication: Authentication = Depends(require_permission("patient.read")),
    service: PatientService = Depends(get_patient_service),
) -> PatientDetailOut:
    detail = await service.detail(
        actor=_actor(request, authentication), patient_id=patient_id
    )
    response.headers["ETag"] = _etag(detail.patient.id, detail.patient.version)
    return to_detail(detail)


@router.patch("/{patient_id}", response_model=PatientDetailOut)
async def update_patient(
    patient_id: str,
    payload: PatientUpdateRequest,
    request: Request,
    response: Response,
    if_match: str | None = Header(default=None, alias="If-Match"),
    authentication: Authentication = Depends(require_permission("patient.update")),
    service: PatientService = Depends(get_patient_service),
) -> PatientDetailOut:
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        raise AppError(400, "patient.nothing_to_update")
    patient = await service.update(
        actor=_actor(request, authentication),
        patient_id=patient_id,
        changes=changes,
        expected_version=_version_from_header(if_match),
    )
    detail = await service.detail(
        actor=_actor(request, authentication), patient_id=patient.id
    )
    response.headers["ETag"] = _etag(patient.id, patient.version)
    return to_detail(detail)


@router.post("/{patient_id}/confirm-identity", response_model=PatientDetailOut)
async def confirm_identity(
    patient_id: str,
    payload: ConfirmIdentityRequest,
    request: Request,
    response: Response,
    authentication: Authentication = Depends(
        require_permission("patient.identity.confirm")
    ),
    service: PatientService = Depends(get_patient_service),
) -> PatientDetailOut:
    patient = await service.confirm_identity(
        actor=_actor(request, authentication),
        patient_id=patient_id,
        data=payload.model_dump(),
    )
    detail = await service.detail(
        actor=_actor(request, authentication), patient_id=patient.id
    )
    response.headers["ETag"] = _etag(patient.id, patient.version)
    return to_detail(detail)


@router.post(
    "/{patient_id}/identifiers",
    response_model=IdentifierOut,
    status_code=status.HTTP_201_CREATED,
)
async def add_identifier(
    patient_id: str,
    payload: IdentifierCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("patient.update")),
    service: PatientService = Depends(get_patient_service),
) -> IdentifierOut:
    identifier = await service.add_identifier(
        actor=_actor(request, authentication),
        patient_id=patient_id,
        kind=payload.kind.upper(),
        value=payload.value,
        valid_from=payload.valid_from,
        valid_to=payload.valid_to,
        issuer=payload.issuer,
    )
    return to_identifier(identifier)


@router.delete("/{patient_id}/identifiers/{identifier_id}", response_model=IdentifierOut)
async def void_identifier(
    patient_id: str,
    identifier_id: str,
    payload: VoidRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("patient.update")),
    service: PatientService = Depends(get_patient_service),
) -> IdentifierOut:
    identifier = await service.void_identifier(
        actor=_actor(request, authentication),
        patient_id=patient_id,
        identifier_id=identifier_id,
        reason=payload.reason,
    )
    return to_identifier(identifier)


@router.get("/{patient_id}/alerts", response_model=list[AlertOut])
async def list_alerts(
    patient_id: str,
    request: Request,
    active_only: bool = Query(default=False),
    authentication: Authentication = Depends(require_permission("patient.read")),
    service: PatientService = Depends(get_patient_service),
) -> list[AlertOut]:
    await service.get_or_404(patient_id)
    alerts = await service.patients.list_alerts(patient_id, active_only=active_only)
    return [to_alert(alert) for alert in alerts]


@router.post(
    "/{patient_id}/alerts", response_model=AlertOut, status_code=status.HTTP_201_CREATED
)
async def create_alert(
    patient_id: str,
    payload: AlertCreateRequest,
    request: Request,
    authentication: Authentication = Depends(
        require_permission("patient.alert.manage")
    ),
    service: PatientService = Depends(get_patient_service),
) -> AlertOut:
    alert = await service.create_alert(
        actor=_actor(request, authentication),
        patient_id=patient_id,
        data=payload.model_dump(),
    )
    return to_alert(alert)


@router.patch("/{patient_id}/alerts/{alert_id}", response_model=AlertOut)
async def close_alert(
    patient_id: str,
    alert_id: str,
    payload: VoidRequest,
    request: Request,
    authentication: Authentication = Depends(
        require_permission("patient.alert.manage")
    ),
    service: PatientService = Depends(get_patient_service),
) -> AlertOut:
    alert = await service.close_alert(
        actor=_actor(request, authentication),
        patient_id=patient_id,
        alert_id=alert_id,
        reason=payload.reason,
    )
    return to_alert(alert)


@router.get("/{patient_id}/consents", response_model=list[ConsentOut])
async def list_consents(
    patient_id: str,
    request: Request,
    authentication: Authentication = Depends(require_permission("patient.read")),
    service: PatientService = Depends(get_patient_service),
) -> list[ConsentOut]:
    await service.get_or_404(patient_id)
    consents = await service.patients.list_consents(patient_id)
    return [to_consent(consent) for consent in consents]


@router.post(
    "/{patient_id}/consents",
    response_model=ConsentOut,
    status_code=status.HTTP_201_CREATED,
)
async def record_consent(
    patient_id: str,
    payload: ConsentCreateRequest,
    request: Request,
    authentication: Authentication = Depends(
        require_permission("patient.consent.manage")
    ),
    service: PatientService = Depends(get_patient_service),
) -> ConsentOut:
    consent = await service.record_consent(
        actor=_actor(request, authentication),
        patient_id=patient_id,
        data=payload.model_dump(),
    )
    return to_consent(consent)


@router.get("/{patient_id}/status", response_model=StatusOut)
async def get_status(
    patient_id: str,
    request: Request,
    authentication: Authentication = Depends(require_permission("patient.read")),
    service: PatientService = Depends(get_patient_service),
) -> StatusOut:
    await service.get_or_404(patient_id)
    return to_status(await service.patients.get_status(patient_id), patient_id)


@router.put("/{patient_id}/status", response_model=StatusOut)
async def override_status(
    patient_id: str,
    payload: StatusOverrideRequest,
    request: Request,
    authentication: Authentication = Depends(
        require_permission("patient.status.override")
    ),
    service: PatientService = Depends(get_patient_service),
) -> StatusOut:
    status_row = await service.override_status(
        actor=_actor(request, authentication),
        patient_id=patient_id,
        data=payload.model_dump(),
    )
    return to_status(status_row, patient_id)


@router.get("/{patient_id}/status/history", response_model=list[StatusHistoryOut])
async def status_history(
    patient_id: str,
    request: Request,
    limit: int = Query(default=50, ge=1, le=200),
    authentication: Authentication = Depends(require_permission("patient.read")),
    service: PatientService = Depends(get_patient_service),
) -> list[StatusHistoryOut]:
    await service.get_or_404(patient_id)
    rows = await service.patients.list_status_history(patient_id, limit=limit)
    return [to_status_history(row) for row in rows]


@router.get("/{patient_id}/next-of-kin", response_model=list[NextOfKinOut])
async def list_next_of_kin(
    patient_id: str,
    request: Request,
    authentication: Authentication = Depends(require_permission("patient.read")),
    service: PatientService = Depends(get_patient_service),
) -> list[NextOfKinOut]:
    await service.get_or_404(patient_id)
    rows = await service.patients.list_next_of_kin(patient_id)
    return [to_next_of_kin(row) for row in rows]


@router.post("/{patient_id}/gdpr/anonymize", response_model=PatientSummaryOut)
async def anonymize_patient(
    patient_id: str,
    payload: AnonymizeRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("gdpr.erase")),
    service: PatientService = Depends(get_patient_service),
) -> PatientSummaryOut:
    patient = await service.anonymize(
        actor=_actor(request, authentication),
        patient_id=patient_id,
        reason=payload.reason,
    )
    return to_summary(patient)
