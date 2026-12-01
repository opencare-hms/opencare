# SPDX-License-Identifier: AGPL-3.0-or-later
"""Endpoint di burocrazia, protocollo, flussi e archivio (docs/04 §8)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request, Response

from opencare.api.deps import (
    client_info,
    get_bureaucracy_service,
    request_id,
    require_permission,
)
from opencare.schemas.bureaucracy import (
    ArchiveItemCreateRequest,
    ArchiveItemOut,
    ArchiveTagOut,
    DeadlineOut,
    DeadlineUpdateRequest,
    FlowBuildRequest,
    FlowDetailOut,
    FlowExportOut,
    FlowIssueOut,
    FlowItemOut,
    NotificationCreateRequest,
    NotificationOut,
    NotificationUpdateRequest,
    ProtocolEntryOut,
    RetentionRuleCreateRequest,
    RetentionRuleOut,
    RetentionRunOut,
    RetentionRunRequest,
    SequenceOut,
    SequenceUpdateRequest,
    TagCreateRequest,
    TagLinkRequest,
)
from opencare.services.auth import Authentication
from opencare.services.bureaucracy import BureaucracyService

router = APIRouter(tags=["bureaucracy"])


def _actor(request: Request, authentication: Authentication):
    ip, user_agent = client_info(request)
    return authentication.actor(ip=ip, user_agent=user_agent, request_id=request_id(request))


# -- protocollo ------------------------------------------------------------
@router.get("/protocol/register", response_model=list[ProtocolEntryOut])
async def protocol_register(
    year: int | None = Query(default=None, ge=2000, le=2100),
    scope: str | None = Query(default=None, max_length=16),
    document_kind: str | None = Query(default=None, max_length=32),
    cursor: str | None = Query(default=None, max_length=26),
    limit: int = Query(default=50, ge=1, le=200),
    authentication: Authentication = Depends(require_permission("protocol.read")),
    service: BureaucracyService = Depends(get_bureaucracy_service),
) -> list[ProtocolEntryOut]:
    del authentication
    rows = await service.register(
        year=year,
        scope=scope.upper() if scope else None,
        document_kind=document_kind,
        cursor=cursor,
        limit=limit,
    )
    return [ProtocolEntryOut(**row) for row in rows]


@router.get("/protocol/register/export")
async def protocol_register_export(
    year: int = Query(ge=2000, le=2100),
    scope: str | None = Query(default=None, max_length=16),
    document_kind: str | None = Query(default=None, max_length=32),
    authentication: Authentication = Depends(require_permission("protocol.read")),
    service: BureaucracyService = Depends(get_bureaucracy_service),
) -> Response:
    del authentication
    data, digest = await service.register_export(
        year=year,
        scope=scope.upper() if scope else None,
        document_kind=document_kind,
    )
    return Response(
        content=data,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="registro-{year}.csv"',
            "X-Content-SHA256": digest,
        },
    )


@router.get("/protocol/sequences", response_model=list[SequenceOut])
async def protocol_sequences(
    authentication: Authentication = Depends(require_permission("admin.config.read")),
    service: BureaucracyService = Depends(get_bureaucracy_service),
) -> list[SequenceOut]:
    del authentication
    return [SequenceOut(**row) for row in await service.sequences()]


@router.patch("/protocol/sequences/{sequence_id}", response_model=SequenceOut)
async def update_sequence(
    sequence_id: str,
    payload: SequenceUpdateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("admin.config.write")),
    service: BureaucracyService = Depends(get_bureaucracy_service),
) -> SequenceOut:
    row = await service.update_sequence(
        actor=_actor(request, authentication),
        sequence_id=sequence_id,
        data=payload.model_dump(),
    )
    return SequenceOut(**row)


# -- flussi ----------------------------------------------------------------
@router.post("/flows/{flow_type}/build", response_model=FlowDetailOut, status_code=201)
async def build_flow(
    flow_type: str,
    payload: FlowBuildRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("flow.build")),
    service: BureaucracyService = Depends(get_bureaucracy_service),
) -> FlowDetailOut:
    result = await service.build_flow(
        actor=_actor(request, authentication),
        flow_type=flow_type,
        data=payload.model_dump(),
    )
    return _flow_detail(result)


@router.get("/flows/exports", response_model=list[FlowExportOut])
async def list_exports(
    flow_type: str | None = Query(default=None),
    status: str | None = Query(default=None),
    limit: int = Query(default=25, ge=1, le=100),
    authentication: Authentication = Depends(require_permission("flow.read")),
    service: BureaucracyService = Depends(get_bureaucracy_service),
) -> list[FlowExportOut]:
    del authentication
    rows = await service.list_exports(flow_type=flow_type, status=status, limit=limit)
    return [FlowExportOut.model_validate(row) for row in rows]


@router.get("/flows/exports/{export_id}", response_model=FlowDetailOut)
async def export_detail(
    export_id: str,
    authentication: Authentication = Depends(require_permission("flow.read")),
    service: BureaucracyService = Depends(get_bureaucracy_service),
) -> FlowDetailOut:
    del authentication
    return _flow_detail(await service.export_detail(export_id))


@router.post("/flows/exports/{export_id}/validate", response_model=FlowExportOut)
async def validate_export(
    export_id: str,
    request: Request,
    authentication: Authentication = Depends(require_permission("flow.validate")),
    service: BureaucracyService = Depends(get_bureaucracy_service),
) -> FlowExportOut:
    export = await service.validate_export(
        actor=_actor(request, authentication), export_id=export_id
    )
    return FlowExportOut.model_validate(export)


@router.get("/flows/exports/{export_id}/download")
async def download_export(
    export_id: str,
    authentication: Authentication = Depends(require_permission("flow.read")),
    service: BureaucracyService = Depends(get_bureaucracy_service),
) -> Response:
    del authentication
    data, export = await service.download_export(export_id)
    extension = export.format.lower()
    return Response(
        content=data,
        media_type="text/csv; charset=utf-8"
        if extension == "csv"
        else "application/xml",
        headers={
            "Content-Disposition": (
                f'attachment; filename="{export.flow_type.lower()}-'
                f'{export.period_start}-{export.period_end}.{extension}"'
            ),
            "X-Flow-SHA256": export.sha256 or "",
        },
    )


@router.post("/flows/exports/{export_id}/close", response_model=FlowExportOut)
async def close_export(
    export_id: str,
    request: Request,
    authentication: Authentication = Depends(require_permission("flow.validate")),
    service: BureaucracyService = Depends(get_bureaucracy_service),
) -> FlowExportOut:
    export = await service.close_export(
        actor=_actor(request, authentication), export_id=export_id
    )
    return FlowExportOut.model_validate(export)


# -- notifiche e scadenze --------------------------------------------------
@router.get("/notifications", response_model=list[NotificationOut])
async def list_notifications(
    kind: str | None = Query(default=None),
    status: str | None = Query(default=None),
    patient_id: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    authentication: Authentication = Depends(require_permission("notification.read")),
    service: BureaucracyService = Depends(get_bureaucracy_service),
) -> list[NotificationOut]:
    del authentication
    rows = await service.list_notifications(
        kind=kind, status=status, patient_id=patient_id, limit=limit
    )
    return [NotificationOut.model_validate(row) for row in rows]


@router.post("/notifications", response_model=NotificationOut, status_code=201)
async def create_notification(
    payload: NotificationCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("notification.create")),
    service: BureaucracyService = Depends(get_bureaucracy_service),
) -> NotificationOut:
    row = await service.create_notification(
        actor=_actor(request, authentication), data=payload.model_dump()
    )
    return NotificationOut.model_validate(row)


@router.patch("/notifications/{notification_id}", response_model=NotificationOut)
async def update_notification(
    notification_id: str,
    payload: NotificationUpdateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("notification.create")),
    service: BureaucracyService = Depends(get_bureaucracy_service),
) -> NotificationOut:
    row = await service.update_notification(
        actor=_actor(request, authentication),
        notification_id=notification_id,
        data=payload.model_dump(exclude_none=True),
    )
    return NotificationOut.model_validate(row)


@router.get("/compliance/deadlines", response_model=list[DeadlineOut])
async def list_deadlines(
    status: str | None = Query(default=None),
    kind: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    authentication: Authentication = Depends(require_permission("compliance.read")),
    service: BureaucracyService = Depends(get_bureaucracy_service),
) -> list[DeadlineOut]:
    del authentication
    rows = await service.list_deadlines(status=status, kind=kind, limit=limit)
    return [DeadlineOut.model_validate(row) for row in rows]


@router.patch("/compliance/deadlines/{deadline_id}", response_model=DeadlineOut)
async def update_deadline(
    deadline_id: str,
    payload: DeadlineUpdateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("compliance.manage")),
    service: BureaucracyService = Depends(get_bureaucracy_service),
) -> DeadlineOut:
    row = await service.update_deadline(
        actor=_actor(request, authentication),
        deadline_id=deadline_id,
        data=payload.model_dump(exclude_none=True),
    )
    return DeadlineOut.model_validate(row)


# -- archivio --------------------------------------------------------------
@router.get("/archive/search", response_model=list[ArchiveItemOut])
async def search_archive(
    q: str = Query(min_length=1, max_length=120),
    category: str | None = Query(default=None),
    status: str | None = Query(default=None),
    tag: str | None = Query(default=None),
    limit: int = Query(default=25, ge=1, le=100),
    authentication: Authentication = Depends(require_permission("archive.read")),
    service: BureaucracyService = Depends(get_bureaucracy_service),
) -> list[ArchiveItemOut]:
    del authentication
    rows = await service.list_archive(
        patient_id=None,
        category=category,
        status=status,
        tag=tag,
        query=q,
        limit=limit,
        cursor=None,
    )
    return [ArchiveItemOut.model_validate(row) for row in rows]


@router.get("/archive/items", response_model=list[ArchiveItemOut])
async def list_archive(
    patient_id: str | None = Query(default=None),
    category: str | None = Query(default=None),
    status: str | None = Query(default=None),
    tag: str | None = Query(default=None),
    cursor: str | None = Query(default=None, max_length=26),
    limit: int = Query(default=25, ge=1, le=100),
    authentication: Authentication = Depends(require_permission("archive.read")),
    service: BureaucracyService = Depends(get_bureaucracy_service),
) -> list[ArchiveItemOut]:
    del authentication
    rows = await service.list_archive(
        patient_id=patient_id,
        category=category,
        status=status,
        tag=tag,
        query=None,
        limit=limit,
        cursor=cursor,
    )
    return [ArchiveItemOut.model_validate(row) for row in rows]


@router.post("/archive/items", response_model=ArchiveItemOut, status_code=201)
async def create_archive_item(
    payload: ArchiveItemCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("archive.create")),
    service: BureaucracyService = Depends(get_bureaucracy_service),
) -> ArchiveItemOut:
    row = await service.create_archive_item(
        actor=_actor(request, authentication), data=payload.model_dump()
    )
    return ArchiveItemOut.model_validate(row)


@router.post("/archive/items/{item_id}/tags", response_model=list[ArchiveTagOut])
async def add_item_tags(
    item_id: str,
    payload: TagLinkRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("archive.create")),
    service: BureaucracyService = Depends(get_bureaucracy_service),
) -> list[ArchiveTagOut]:
    rows = await service.add_archive_tags(
        actor=_actor(request, authentication), item_id=item_id, tags=payload.tags
    )
    return [ArchiveTagOut.model_validate(row) for row in rows]


@router.get("/archive/tags", response_model=list[ArchiveTagOut])
async def list_tags(
    authentication: Authentication = Depends(require_permission("archive.read")),
    service: BureaucracyService = Depends(get_bureaucracy_service),
) -> list[ArchiveTagOut]:
    del authentication
    return [ArchiveTagOut.model_validate(row) for row in await service.list_tags()]


@router.post("/archive/tags", response_model=ArchiveTagOut, status_code=201)
async def create_tag(
    payload: TagCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("archive.create")),
    service: BureaucracyService = Depends(get_bureaucracy_service),
) -> ArchiveTagOut:
    row = await service.create_tag(
        actor=_actor(request, authentication), data=payload.model_dump()
    )
    return ArchiveTagOut.model_validate(row)


# -- retention -------------------------------------------------------------
@router.get("/retention-rules", response_model=list[RetentionRuleOut])
async def list_retention_rules(
    authentication: Authentication = Depends(require_permission("admin.config.read")),
    service: BureaucracyService = Depends(get_bureaucracy_service),
) -> list[RetentionRuleOut]:
    del authentication
    return [RetentionRuleOut.model_validate(row) for row in await service.list_rules()]


@router.post("/retention-rules", response_model=RetentionRuleOut, status_code=201)
async def create_retention_rule(
    payload: RetentionRuleCreateRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("admin.config.write")),
    service: BureaucracyService = Depends(get_bureaucracy_service),
) -> RetentionRuleOut:
    row = await service.create_rule(
        actor=_actor(request, authentication), data=payload.model_dump()
    )
    return RetentionRuleOut.model_validate(row)


@router.post("/retention/run", response_model=RetentionRunOut)
async def run_retention(
    payload: RetentionRunRequest,
    request: Request,
    authentication: Authentication = Depends(require_permission("retention.execute")),
    service: BureaucracyService = Depends(get_bureaucracy_service),
) -> RetentionRunOut:
    return RetentionRunOut(
        **await service.run_retention(
            actor=_actor(request, authentication), approved=payload.approved
        )
    )


def _flow_detail(result) -> FlowDetailOut:
    return FlowDetailOut(
        export=FlowExportOut.model_validate(result.export),
        items=[FlowItemOut.model_validate(item) for item in result.items],
        issues=[FlowIssueOut.model_validate(issue) for issue in result.issues],
    )
