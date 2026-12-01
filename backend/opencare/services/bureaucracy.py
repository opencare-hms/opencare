# SPDX-License-Identifier: AGPL-3.0-or-later
"""Casi d'uso della burocrazia: protocollo, flussi, notifiche, archivio.

Regole applicate:

- il registro di protocollo è append-only; ogni voce nasce dall'emissione di un
  documento e non viene mai riscritta;
- le numerazioni si correggono solo in avanti (``next_value`` maggiore
  dell'ultimo numero emesso) e con motivazione;
- un flusso con errori bloccanti non si valida e non si chiude;
- una notifica obbligatoria genera una scadenza di compliance;
- lo scarto d'archivio è tracciato e, se la regola lo richiede, passa da
  ``PENDING_DISPOSAL`` solo dopo approvazione esplicita.
"""

from __future__ import annotations

import csv
import io
import json
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

from sqlalchemy.ext.asyncio import AsyncSession

from opencare.core.artifacts import ArtifactStore
from opencare.core.config import Settings
from opencare.core.errors import AppError
from opencare.core.ids import new_ulid
from opencare.core.timeutil import utcnow
from opencare.db.models import (
    ArchiveItem,
    ArchiveTag,
    ComplianceDeadline,
    FlowExport,
    FlowExportItem,
    FlowIssue,
    MandatoryNotification,
    RetentionRule,
)
from opencare.domain import enums
from opencare.domain.actor import Actor
from opencare.repositories.bureaucracy import (
    ArchiveRepository,
    DeadlineRepository,
    FlowRepository,
    NotificationRepository,
    ProtocolRepository,
)
from opencare.repositories.patients import PatientRepository
from opencare.services.audit import AuditService


@dataclass(frozen=True)
class FlowResult:
    export: FlowExport
    items: list[FlowExportItem]
    issues: list[FlowIssue]


def _date(value: Any, field: str) -> date:
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, str) and value:
        try:
            return date.fromisoformat(value)
        except ValueError as exc:
            raise AppError(422, "flow.period_invalid", {"field": field}) from exc
    raise AppError(422, "flow.period_required", {"field": field})


def _iso(value: datetime | None) -> str:
    return value.isoformat(timespec="seconds") if value else ""


def _csv(rows: list[dict[str, Any]]) -> bytes:
    if not rows:
        return b""
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(rows[0].keys()), lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({key: row.get(key, "") for key in writer.fieldnames or []})
    return buffer.getvalue().encode("utf-8")


def _xml(rows: list[dict[str, Any]], flow_type: str) -> bytes:
    root = ET.Element("export", {"flow_type": flow_type})
    for row in rows:
        record = ET.SubElement(root, "record")
        for key, value in row.items():
            field = ET.SubElement(record, "field", {"name": key})
            field.text = "" if value is None else str(value)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


class BureaucracyService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self.session = session
        self.settings = settings
        self.protocol = ProtocolRepository(session)
        self.flows = FlowRepository(session)
        self.notifications = NotificationRepository(session)
        self.deadlines = DeadlineRepository(session)
        self.archive = ArchiveRepository(session)
        self.patients = PatientRepository(session)
        self.audit = AuditService(session)
        self.store = ArtifactStore(settings.artifact_dir)

    # -- protocollo -------------------------------------------------------
    async def register(
        self,
        *,
        year: int | None,
        scope: str | None,
        document_kind: str | None,
        cursor: str | None,
        limit: int,
    ) -> list[dict]:
        return await self.protocol.register(
            year=year,
            scope=scope,
            document_kind=document_kind,
            cursor=cursor,
            limit=limit,
        )

    async def register_export(
        self, *, year: int, scope: str | None, document_kind: str | None
    ) -> tuple[bytes, str]:
        rows = await self.protocol.register_export(
            year=year, scope=scope, document_kind=document_kind
        )
        data = _csv(
            [
                {
                    "protocollo": row["formatted_number"],
                    "anno": row["year"],
                    "numero": row["number"],
                    "ambito": row["scope"],
                    "tipo": row["document_kind"],
                    "cartella": row.get("chart_number") or "",
                    "paziente": " ".join(
                        filter(None, [row.get("last_name"), row.get("first_name")])
                    ),
                    "registrato_il": (
                        row["registered_at"].isoformat(timespec="seconds")
                        if hasattr(row.get("registered_at"), "isoformat")
                        else str(row.get("registered_at") or "")
                    ),
                    "operatore": row.get("registered_by_username") or "",
                }
                for row in rows
            ]
        )
        path, digest = self.store.save(
            folder="protocol", name=f"registro-{year}", data=data, extension="csv"
        )
        return data, digest

    async def sequences(self) -> list[dict[str, Any]]:
        return [
            {
                "id": row.id,
                "scope": row.scope,
                "year": row.year,
                "prefix": row.prefix,
                "next_value": row.next_value,
            }
            for row in await self.protocol.sequences()
        ]

    async def update_sequence(
        self, *, actor: Actor, sequence_id: str, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        sequence = await self.protocol.sequence(sequence_id)
        if sequence is None:
            raise AppError(404, "protocol.sequence_not_found")
        reason = str(data.get("reason") or "").strip()
        if len(reason) < 10:
            raise AppError(422, "protocol.reason_required", {"min_length": 10})
        prefix = data.get("prefix")
        if prefix is not None:
            cleaned = str(prefix).strip().upper()
            if not cleaned or len(cleaned) > 12:
                raise AppError(422, "protocol.prefix_invalid")
            sequence.prefix = cleaned
        if data.get("next_value") is not None:
            try:
                next_value = int(data["next_value"])
            except (TypeError, ValueError) as exc:
                raise AppError(422, "protocol.next_value_invalid") from exc
            last = await self.protocol.max_number(sequence.scope, sequence.year)
            if next_value < 1 or next_value <= last:
                raise AppError(
                    422,
                    "protocol.next_value_behind_register",
                    {"next_value": next_value, "last_number": last},
                )
            sequence.next_value = next_value
        await self.session.flush()
        await self.audit.record(
            action="protocol.sequence_updated",
            entity="sequence_counter",
            entity_id=sequence.id,
            actor=actor,
            reason=reason[:300],
        )
        await self.session.commit()
        return {
            "id": sequence.id,
            "scope": sequence.scope,
            "year": sequence.year,
            "prefix": sequence.prefix,
            "next_value": sequence.next_value,
        }

    # -- flussi -----------------------------------------------------------
    async def build_flow(
        self, *, actor: Actor, flow_type: str, data: Mapping[str, Any]
    ) -> FlowResult:
        normalized = flow_type.upper()
        if normalized not in enums.FLOW_TYPES:
            raise AppError(422, "flow.type_invalid", {"flow_type": normalized})
        start = _date(data.get("period_start"), "period_start")
        end = _date(data.get("period_end"), "period_end")
        if end < start:
            raise AppError(422, "flow.period_invalid", {"field": "period_end"})
        if (end - start).days > 366:
            raise AppError(422, "flow.period_too_long", {"max_days": 366})
        fmt = str(data.get("format") or "CSV").upper()
        if fmt not in enums.FLOW_FORMATS:
            raise AppError(422, "flow.format_invalid", {"format": fmt})

        records, issues = await self._collect(normalized, start, end)
        rows = [record["payload"] for record in records]
        data_bytes = _csv(rows) if fmt == "CSV" else _xml(rows, normalized)
        errors = sum(1 for issue in issues if issue["severity"] == "ERROR")
        export = FlowExport(
            id=new_ulid(),
            flow_type=normalized,
            period_start=start,
            period_end=end,
            status="DRAFT",
            format=fmt,
            records_count=len(records),
            errors_count=errors,
            created_by=actor.user_id or "",
        )
        path, digest = self.store.save(
            folder="flows",
            name=f"{normalized.lower()}-{start.isoformat()}-{end.isoformat()}",
            data=data_bytes,
            extension=fmt.lower(),
        )
        export.file_path = path
        export.sha256 = digest
        await self.flows.add_export(export)
        items = [
            FlowExportItem(
                id=new_ulid(),
                export_id=export.id,
                record_type=record["record_type"],
                record_id=record["record_id"],
                payload_json=json.dumps(
                    record["payload"], ensure_ascii=False, sort_keys=True
                ),
                valid=not any(
                    issue["record_id"] == record["record_id"]
                    and issue["severity"] == "ERROR"
                    for issue in issues
                ),
            )
            for record in records
        ]
        if items:
            await self.flows.add_items(items)
        created_issues = [
            FlowIssue(
                id=new_ulid(),
                export_id=export.id,
                record_id=issue["record_id"],
                severity=issue["severity"],
                field=issue.get("field"),
                code=issue["code"],
                detail=issue.get("detail"),
            )
            for issue in issues
        ]
        if created_issues:
            await self.flows.add_issues(created_issues)
        await self.audit.record(
            action="flow.built",
            entity="flow_export",
            entity_id=export.id,
            actor=actor,
            reason=f"{normalized} {start.isoformat()}..{end.isoformat()}",
            after_hash=digest,
        )
        await self.session.commit()
        return FlowResult(export=export, items=items, issues=created_issues)

    async def _collect(
        self, flow_type: str, start: date, end: date
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        if flow_type == "SDO":
            return await self._sdo(start, end)
        if flow_type == "ER_ACCESSI":
            return await self._er(start, end)
        if flow_type == "VACCINAZIONI":
            return await self._vaccinations(start, end)
        return await self._morbidity(start, end)

    async def _vaccinations(
        self, start: date, end: date
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        rows = await self.flows.vaccination_rows(start, end)
        records: list[dict[str, Any]] = []
        issues: list[dict[str, Any]] = []
        for vaccination, vaccine, patient in rows:
            payload = {
                "cartella": patient.chart_number,
                "sesso": patient.sex,
                "nascita": patient.birth_date.isoformat() if patient.birth_date else "",
                "vaccino": vaccine.code,
                "dose": vaccination.dose_number,
                "data": vaccination.administered_on.isoformat(),
                "lotto": vaccination.lot_number or "",
                "sede": vaccination.site or "",
            }
            records.append(
                {
                    "record_type": "VACCINATION",
                    "record_id": vaccination.id,
                    "payload": payload,
                }
            )
            if not vaccination.lot_number:
                issues.append(
                    {
                        "record_id": vaccination.id,
                        "severity": "WARNING",
                        "field": "lotto",
                        "code": "flow.vaccinations.lot_missing",
                        "detail": "Numero di lotto non registrato",
                    }
                )
        return records, issues

    async def _sdo(
        self, start: date, end: date
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        rows = await self.flows.sdo_rows(start, end)
        admissions = [row[0] for row in rows]
        diagnoses = await self.flows.primary_diagnoses([item.id for item in admissions])
        records: list[dict[str, Any]] = []
        issues: list[dict[str, Any]] = []
        for admission, _encounter, patient, discharge_type, department in rows:
            diagnosis = diagnoses.get(admission.id)
            payload = {
                "cartella": patient.chart_number,
                "sesso": patient.sex,
                "nascita": patient.birth_date.isoformat() if patient.birth_date else "",
                "ricovero": _iso(admission.admitted_at),
                "dimissione": _iso(admission.discharged_at),
                "degenza_giorni": admission.los_days or "",
                "reparto": department.code if department else "",
                "modalita_dimissione": discharge_type.code if discharge_type else "",
                "esito": admission.discharge_outcome or "",
                "icd9cm": admission.icd10_discharge_enc or "",
                "diagnosi": (diagnosis.description_enc if diagnosis else "") or "",
            }
            records.append(
                {"record_type": "ADMISSION", "record_id": admission.id, "payload": payload}
            )
            if not admission.icd10_discharge_enc:
                issues.append(
                    {
                        "record_id": admission.id,
                        "severity": "ERROR",
                        "field": "icd9cm",
                        "code": "flow.sdo.diagnosis_missing",
                        "detail": "Diagnosi di dimissione codificata assente",
                    }
                )
            if discharge_type is None:
                issues.append(
                    {
                        "record_id": admission.id,
                        "severity": "ERROR",
                        "field": "modalita_dimissione",
                        "code": "flow.sdo.discharge_type_missing",
                        "detail": "Tipo di dimissione assente",
                    }
                )
            if admission.los_days is None:
                issues.append(
                    {
                        "record_id": admission.id,
                        "severity": "WARNING",
                        "field": "degenza_giorni",
                        "code": "flow.sdo.los_missing",
                        "detail": "Giorni di degenza non calcolati",
                    }
                )
        return records, issues

    async def _er(
        self, start: date, end: date
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        rows = await self.flows.er_rows(start, end)
        records: list[dict[str, Any]] = []
        issues: list[dict[str, Any]] = []
        for access, patient in rows:
            payload = {
                "accesso": access.access_number,
                "cartella": patient.chart_number,
                "arrivo": _iso(access.registered_at),
                "triage": _iso(access.triaged_at),
                "chiusura": _iso(access.closed_at),
                "codice_colore": access.current_triage_code or "",
                "stato": access.state,
                "modalita_arrivo": access.arrival_mode,
                "anonimo": "SI" if access.is_anonymous else "NO",
            }
            records.append(
                {"record_type": "ER_ACCESS", "record_id": access.id, "payload": payload}
            )
            if not access.current_triage_code:
                issues.append(
                    {
                        "record_id": access.id,
                        "severity": "ERROR",
                        "field": "codice_colore",
                        "code": "flow.er.triage_missing",
                        "detail": "Accesso senza codice di triage",
                    }
                )
            if access.closed_at is None:
                issues.append(
                    {
                        "record_id": access.id,
                        "severity": "WARNING",
                        "field": "chiusura",
                        "code": "flow.er.open_access",
                        "detail": "Accesso ancora aperto nel periodo estratto",
                    }
                )
        return records, issues

    async def _morbidity(
        self, start: date, end: date
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        rows = await self.flows.morbidity_rows(start, end)
        records: list[dict[str, Any]] = []
        issues: list[dict[str, Any]] = []
        for diagnosis, encounter, patient in rows:
            payload = {
                "cartella": patient.chart_number,
                "sesso": patient.sex,
                "nascita": patient.birth_date.isoformat() if patient.birth_date else "",
                "data": _iso(diagnosis.diagnosed_at),
                "sistema": diagnosis.coding_system,
                "codice": diagnosis.code,
                "descrizione": diagnosis.description_enc or "",
                "tipo": diagnosis.kind,
                "incontro": encounter.type,
            }
            records.append(
                {"record_type": "DIAGNOSIS", "record_id": diagnosis.id, "payload": payload}
            )
            if not diagnosis.code:
                issues.append(
                    {
                        "record_id": diagnosis.id,
                        "severity": "ERROR",
                        "field": "codice",
                        "code": "flow.morbidity.code_missing",
                        "detail": "Diagnosi senza codice",
                    }
                )
        return records, issues

    async def list_exports(
        self, *, flow_type: str | None, status: str | None, limit: int
    ) -> list[FlowExport]:
        return await self.flows.list_exports(
            flow_type=flow_type.upper() if flow_type else None,
            status=status.upper() if status else None,
            limit=limit,
        )

    async def export_detail(self, export_id: str) -> FlowResult:
        export = await self.flows.get(export_id)
        if export is None:
            raise AppError(404, "flow.export_not_found")
        return FlowResult(
            export=export,
            items=await self.flows.items(export_id),
            issues=await self.flows.issues(export_id),
        )

    async def validate_export(self, *, actor: Actor, export_id: str) -> FlowExport:
        result = await self.export_detail(export_id)
        export = result.export
        if export.status != "DRAFT":
            raise AppError(409, "flow.status_invalid", {"status": export.status})
        blocking = [issue for issue in result.issues if issue.severity == "ERROR"]
        if blocking:
            raise AppError(
                409,
                "flow.errors_blocking",
                {
                    "count": len(blocking),
                    "issues": [
                        {"record_id": issue.record_id, "code": issue.code}
                        for issue in blocking[:50]
                    ],
                },
            )
        export.status = "VALIDATED"
        export.validated_at = utcnow()
        await self.session.flush()
        await self.audit.record(
            action="flow.validated",
            entity="flow_export",
            entity_id=export.id,
            actor=actor,
            reason=f"{export.flow_type} records={export.records_count}",
            after_hash=export.sha256,
        )
        await self.session.commit()
        return export

    async def download_export(self, export_id: str) -> tuple[bytes, FlowExport]:
        export = await self.flows.get(export_id)
        if export is None:
            raise AppError(404, "flow.export_not_found")
        if not export.file_path:
            raise AppError(409, "flow.file_missing")
        data = self.store.read(export.file_path)
        if export.sha256 and self.store.digest(export.file_path) != export.sha256:
            raise AppError(500, "flow.file_corrupted", {"id": export.id})
        return data, export

    async def close_export(self, *, actor: Actor, export_id: str) -> FlowExport:
        export = await self.flows.get(export_id)
        if export is None:
            raise AppError(404, "flow.export_not_found")
        if export.status != "VALIDATED":
            raise AppError(409, "flow.validate_before_close", {"status": export.status})
        export.status = "CLOSED"
        export.closed_at = utcnow()
        await self.session.flush()
        await self.audit.record(
            action="flow.closed",
            entity="flow_export",
            entity_id=export.id,
            actor=actor,
            reason=f"{export.flow_type} hash={export.sha256[:16] if export.sha256 else ''}",
            after_hash=export.sha256,
        )
        await self.session.commit()
        return export

    # -- notifiche e scadenze ---------------------------------------------
    async def list_notifications(
        self,
        *,
        kind: str | None,
        status: str | None,
        patient_id: str | None,
        limit: int,
    ) -> list[MandatoryNotification]:
        return await self.notifications.list(
            kind=kind.upper() if kind else None,
            status=status.upper() if status else None,
            patient_id=patient_id,
            limit=limit,
        )

    async def create_notification(
        self, *, actor: Actor, data: Mapping[str, Any]
    ) -> MandatoryNotification:
        patient = await self.patients.get(str(data.get("patient_id") or ""))
        if patient is None:
            raise AppError(404, "patient.not_found")
        kind = str(data.get("kind") or "").upper()
        if kind not in enums.NOTIFICATION_KINDS:
            raise AppError(422, "notification.kind_invalid", {"kind": kind})
        recipient = str(data.get("recipient") or "").strip()
        if not recipient:
            raise AppError(422, "notification.recipient_required")
        notified_at = utcnow()
        deadline_at = data.get("deadline_at")
        if isinstance(deadline_at, str):
            deadline_at = datetime.fromisoformat(deadline_at)
        if deadline_at is None and kind == "INFECTIOUS_DISEASE":
            deadline_at = notified_at + timedelta(hours=48)
        notification = MandatoryNotification(
            id=new_ulid(),
            patient_id=patient.id,
            kind=kind,
            disease_code=(str(data.get("disease_code")).strip() or None)
            if data.get("disease_code")
            else None,
            notified_at=notified_at,
            recipient=recipient,
            document_id=data.get("document_id"),
            status="DRAFT",
            deadline_at=deadline_at,
            notes_enc=data.get("notes"),
            created_by=actor.user_id or "",
        )
        await self.notifications.add(notification)
        if deadline_at is not None:
            await self.deadlines.add(
                ComplianceDeadline(
                    id=new_ulid(),
                    kind="NOTIFICATION",
                    reference_id=notification.id,
                    due_at=deadline_at,
                    status="OPEN",
                    owner_id=actor.user_id,
                )
            )
        await self.audit.record(
            action="notification.created",
            entity="mandatory_notification",
            entity_id=notification.id,
            patient_id=patient.id,
            actor=actor,
            reason=f"{kind} → {recipient}",
        )
        await self.session.commit()
        return notification

    async def update_notification(
        self, *, actor: Actor, notification_id: str, data: Mapping[str, Any]
    ) -> MandatoryNotification:
        notification = await self.notifications.get(notification_id)
        if notification is None:
            raise AppError(404, "notification.not_found")
        status = str(data.get("status") or "").upper()
        if status not in enums.NOTIFICATION_STATUSES:
            raise AppError(422, "notification.status_invalid", {"status": status})
        allowed = {
            "DRAFT": {"SENT", "CANCELLED"},
            "SENT": {"ACKNOWLEDGED", "CANCELLED"},
            "ACKNOWLEDGED": set(),
            "CANCELLED": set(),
        }
        if status not in allowed[notification.status]:
            raise AppError(
                409,
                "notification.transition_invalid",
                {"from": notification.status, "to": status},
            )
        if data.get("recipient"):
            notification.recipient = str(data["recipient"]).strip()
        if data.get("notes"):
            notification.notes_enc = str(data["notes"])
        notification.status = status
        await self.session.flush()
        if status == "ACKNOWLEDGED":
            deadline = await self.deadlines.for_reference(
                "NOTIFICATION", notification.id
            )
            if deadline is not None and deadline.status == "OPEN":
                deadline.status = "DONE"
                deadline.completed_at = utcnow()
        await self.audit.record(
            action="notification.updated",
            entity="mandatory_notification",
            entity_id=notification.id,
            patient_id=notification.patient_id,
            actor=actor,
            reason=f"status={status}",
        )
        await self.session.commit()
        return notification

    async def list_deadlines(
        self, *, status: str | None, kind: str | None, limit: int
    ) -> list[ComplianceDeadline]:
        return await self.deadlines.list(
            status=status.upper() if status else None,
            kind=kind.upper() if kind else None,
            limit=limit,
        )

    async def update_deadline(
        self, *, actor: Actor, deadline_id: str, data: Mapping[str, Any]
    ) -> ComplianceDeadline:
        deadline = await self.deadlines.get(deadline_id)
        if deadline is None:
            raise AppError(404, "compliance.deadline_not_found")
        if deadline.status in ("DONE", "CANCELLED"):
            raise AppError(409, "compliance.deadline_closed", {"status": deadline.status})
        status = str(data.get("status") or "DONE").upper()
        if status not in enums.DEADLINE_STATUSES:
            raise AppError(422, "compliance.status_invalid", {"status": status})
        if data.get("due_at"):
            value = data["due_at"]
            deadline.due_at = (
                datetime.fromisoformat(value) if isinstance(value, str) else value
            )
        deadline.status = status
        deadline.completed_at = utcnow() if status == "DONE" else None
        if data.get("notes"):
            deadline.notes_enc = str(data["notes"])
        await self.session.flush()
        await self.audit.record(
            action="compliance.deadline_updated",
            entity="compliance_deadline",
            entity_id=deadline.id,
            actor=actor,
            reason=f"status={status}",
        )
        await self.session.commit()
        return deadline

    # -- archivio e retention ---------------------------------------------
    async def list_archive(
        self,
        *,
        patient_id: str | None,
        category: str | None,
        status: str | None,
        tag: str | None,
        query: str | None,
        limit: int,
        cursor: str | None,
    ) -> list[ArchiveItem]:
        return await self.archive.list_items(
            patient_id=patient_id,
            category=category,
            status=status.upper() if status else None,
            tag=tag.upper() if tag else None,
            query=query,
            limit=limit,
            cursor=cursor,
        )

    async def create_archive_item(
        self, *, actor: Actor, data: Mapping[str, Any]
    ) -> ArchiveItem:
        title = str(data.get("title") or "").strip()
        category = str(data.get("category") or "").strip().upper()
        if not title:
            raise AppError(422, "archive.title_required")
        if not category:
            raise AppError(422, "archive.category_required")
        patient_id = data.get("patient_id")
        if patient_id:
            patient = await self.patients.get(str(patient_id))
            if patient is None:
                raise AppError(404, "patient.not_found")
        storage_path = data.get("storage_path")
        sha256 = data.get("sha256")
        document_id = data.get("document_id")
        if document_id:
            found = await self.archive.latest_document_artifact(str(document_id))
            if found is None:
                raise AppError(409, "archive.document_not_archived", {"document_id": document_id})
            artifact, document = found
            storage_path = artifact.storage_path
            sha256 = artifact.sha256
            patient_id = patient_id or document.patient_id
        rule = await self.archive.rule_by_category(category)
        retain_until = data.get("retain_until")
        if isinstance(retain_until, str):
            retain_until = date.fromisoformat(retain_until)
        if retain_until is None and rule is not None:
            today = utcnow().date()
            try:
                retain_until = today.replace(year=today.year + rule.retention_years)
            except ValueError:
                retain_until = today.replace(
                    year=today.year + rule.retention_years, day=28
                )
        item = ArchiveItem(
            id=new_ulid(),
            patient_id=patient_id,
            document_id=document_id,
            title=title,
            category=category,
            storage_path=storage_path,
            sha256=sha256,
            created_at=utcnow(),
            retain_until=retain_until,
            retention_rule_id=rule.id if rule else None,
            status="ACTIVE",
            notes_enc=data.get("notes"),
            created_by=actor.user_id or "",
        )
        await self.archive.add_item(item)
        await self.audit.record(
            action="archive.item_created",
            entity="archive_item",
            entity_id=item.id,
            patient_id=patient_id,
            actor=actor,
            reason=category,
        )
        await self.session.commit()
        return item

    async def add_archive_tags(
        self, *, actor: Actor, item_id: str, tags: list[str]
    ) -> list[ArchiveTag]:
        item = await self.archive.get_item(item_id)
        if item is None:
            raise AppError(404, "archive.item_not_found")
        linked: list[ArchiveTag] = []
        for code in tags:
            tag = await self.archive.tag_by_code(str(code).strip().upper())
            if tag is None:
                raise AppError(404, "archive.tag_not_found", {"code": code})
            await self.archive.link_tag(item.id, tag.id)
            linked.append(tag)
        await self.audit.record(
            action="archive.tags_added",
            entity="archive_item",
            entity_id=item.id,
            patient_id=item.patient_id,
            actor=actor,
            reason=",".join(tag.code for tag in linked)[:300],
        )
        await self.session.commit()
        return linked

    async def item_tags(self, item_id: str) -> list[ArchiveTag]:
        return await self.archive.item_tags(item_id)

    async def list_tags(self) -> list[ArchiveTag]:
        return await self.archive.tags()

    async def create_tag(self, *, actor: Actor, data: Mapping[str, Any]) -> ArchiveTag:
        code = str(data.get("code") or "").strip().upper()
        if not code:
            raise AppError(422, "archive.tag_code_required")
        if await self.archive.tag_by_code(code) is not None:
            raise AppError(409, "archive.tag_exists", {"code": code})
        tag = ArchiveTag(
            id=new_ulid(),
            code=code,
            label_key=str(data.get("label_key") or f"archive.tags.{code.lower()}"),
        )
        await self.archive.add_tag(tag)
        await self.audit.record(
            action="archive.tag_created",
            entity="archive_tag",
            entity_id=tag.id,
            actor=actor,
            reason=code,
        )
        await self.session.commit()
        return tag

    async def list_rules(self) -> list[RetentionRule]:
        return await self.archive.rules()

    async def create_rule(self, *, actor: Actor, data: Mapping[str, Any]) -> RetentionRule:
        category = str(data.get("category") or "").strip().upper()
        if not category:
            raise AppError(422, "retention.category_required")
        try:
            years = int(data.get("retention_years"))
        except (TypeError, ValueError) as exc:
            raise AppError(422, "retention.years_invalid") from exc
        if years < 1:
            raise AppError(422, "retention.years_invalid")
        action = str(data.get("disposal_action") or "REVIEW").upper()
        if action not in enums.RETENTION_ACTIONS:
            raise AppError(422, "retention.action_invalid", {"action": action})
        if await self.archive.rule_by_category(category) is not None:
            raise AppError(409, "retention.category_exists", {"category": category})
        rule = RetentionRule(
            id=new_ulid(),
            category=category,
            retention_years=years,
            disposal_action=action,
            requires_approval=bool(data.get("requires_approval", True)),
            active=bool(data.get("active", True)),
        )
        await self.archive.add_rule(rule)
        await self.audit.record(
            action="retention.rule_created",
            entity="retention_rule",
            entity_id=rule.id,
            actor=actor,
            reason=f"{category} {years}y {action}",
        )
        await self.session.commit()
        return rule

    async def run_retention(
        self, *, actor: Actor, approved: bool
    ) -> dict[str, int]:
        today = utcnow().date()
        items = await self.archive.due_items(today)
        pending = 0
        disposed = 0
        files_deleted = 0
        rules = {rule.id: rule for rule in await self.archive.rules()}
        for item in items:
            rule = rules.get(item.retention_rule_id or "")
            requires_approval = bool(rule.requires_approval) if rule else True
            if requires_approval and not approved:
                item.status = "PENDING_DISPOSAL"
                pending += 1
                continue
            item.status = "DISPOSED"
            disposed += 1
            if rule and rule.disposal_action == "DELETE" and item.storage_path:
                if self._delete_artifact(item.storage_path):
                    files_deleted += 1
        await self.session.flush()
        await self.audit.record(
            action="retention.run",
            entity="archive_item",
            actor=actor,
            reason=(
                f"candidati={len(items)} sospesi={pending} scartati={disposed} "
                f"file_rimossi={files_deleted}"
            ),
        )
        await self.session.commit()
        return {
            "candidates": len(items),
            "pending_disposal": pending,
            "disposed": disposed,
            "files_deleted": files_deleted,
        }

    def _delete_artifact(self, relative_path: str) -> bool:
        root = Path(self.settings.artifact_dir).resolve()
        target = (root / relative_path).resolve()
        if root not in target.parents:
            return False
        if target.is_file():
            target.unlink()
            return True
        return False


__all__ = ["BureaucracyService", "FlowResult"]
