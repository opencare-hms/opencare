# SPDX-License-Identifier: AGPL-3.0-or-later
"""Repository della burocrazia (nessun commit, ADR-03)."""

from __future__ import annotations

from datetime import date

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from opencare.db.models import (
    Admission,
    ArchiveItem,
    ArchiveItemTag,
    ArchiveTag,
    ClinicalDocument,
    ComplianceDeadline,
    Department,
    Diagnosis,
    DischargeType,
    DocumentArtifact,
    DocumentVersion,
    Encounter,
    ErAccess,
    FlowExport,
    FlowExportItem,
    FlowIssue,
    MandatoryNotification,
    Patient,
    ProtocolEntry,
    RetentionRule,
    SequenceCounter,
    User,
    Vaccination,
    Vaccine,
)


class ProtocolRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add_entry(self, entry: ProtocolEntry) -> ProtocolEntry:
        self.session.add(entry)
        await self.session.flush()
        return entry

    async def register(
        self,
        *,
        year: int | None,
        scope: str | None,
        document_kind: str | None,
        cursor: str | None,
        limit: int,
    ) -> list[dict]:
        conditions = ["1 = 1"]
        params: dict[str, object] = {"limit": limit}
        if year is not None:
            conditions.append("pe.year = :year")
            params["year"] = year
        if scope:
            conditions.append("pe.scope = :scope")
            params["scope"] = scope
        if document_kind:
            conditions.append("pe.document_kind = :kind")
            params["kind"] = document_kind
        if cursor:
            conditions.append(
                "pe.registered_at <= (SELECT registered_at FROM protocol_entries "
                "WHERE id = :cursor)"
            )
            params["cursor"] = cursor
        result = await self.session.execute(
            text(
                "SELECT pe.id, pe.scope, pe.year, pe.number, pe.formatted_number, "
                "pe.document_kind, pe.document_id, pe.patient_id, pe.registered_at, "
                "pe.registered_by, u.username AS registered_by_username, "
                "p.chart_number, p.last_name, p.first_name "
                "FROM protocol_entries pe "
                "LEFT JOIN users u ON u.id = pe.registered_by "
                "LEFT JOIN patients p ON p.id = pe.patient_id "
                f"WHERE {' AND '.join(conditions)} "
                "ORDER BY pe.registered_at DESC, pe.id DESC LIMIT :limit"
            ),
            params,
        )
        return [dict(row) for row in result.mappings()]

    async def register_export(
        self, *, year: int, scope: str | None, document_kind: str | None
    ) -> list[dict]:
        rows = await self.register(
            year=year, scope=scope, document_kind=document_kind, cursor=None, limit=5000
        )
        return rows

    async def max_number(self, scope: str, year: int) -> int:
        value = await self.session.scalar(
            select(func.max(ProtocolEntry.number)).where(
                ProtocolEntry.scope == scope, ProtocolEntry.year == year
            )
        )
        return int(value or 0)

    async def sequences(self) -> list[SequenceCounter]:
        return list(
            (
                await self.session.scalars(
                    select(SequenceCounter).order_by(
                        SequenceCounter.scope, SequenceCounter.year
                    )
                )
            ).all()
        )

    async def sequence(self, sequence_id: str) -> SequenceCounter | None:
        return await self.session.get(SequenceCounter, sequence_id)


class FlowRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add_export(self, export: FlowExport) -> FlowExport:
        self.session.add(export)
        await self.session.flush()
        return export

    async def add_items(self, items: list[FlowExportItem]) -> None:
        self.session.add_all(items)
        await self.session.flush()

    async def add_issues(self, issues: list[FlowIssue]) -> None:
        self.session.add_all(issues)
        await self.session.flush()

    async def get(self, export_id: str) -> FlowExport | None:
        return await self.session.get(FlowExport, export_id)

    async def list_exports(
        self, *, flow_type: str | None, status: str | None, limit: int
    ) -> list[FlowExport]:
        stmt = select(FlowExport)
        if flow_type:
            stmt = stmt.where(FlowExport.flow_type == flow_type)
        if status:
            stmt = stmt.where(FlowExport.status == status)
        stmt = stmt.order_by(FlowExport.created_at.desc()).limit(limit)
        return list((await self.session.scalars(stmt)).all())

    async def items(self, export_id: str) -> list[FlowExportItem]:
        return list(
            (
                await self.session.scalars(
                    select(FlowExportItem)
                    .where(FlowExportItem.export_id == export_id)
                    .order_by(FlowExportItem.id)
                )
            ).all()
        )

    async def issues(self, export_id: str) -> list[FlowIssue]:
        return list(
            (
                await self.session.scalars(
                    select(FlowIssue)
                    .where(FlowIssue.export_id == export_id)
                    .order_by(FlowIssue.severity, FlowIssue.id)
                )
            ).all()
        )

    async def sdo_rows(self, start: date, end: date) -> list[tuple]:
        stmt = (
            select(Admission, Encounter, Patient, DischargeType, Department)
            .join(Encounter, Encounter.id == Admission.encounter_id)
            .join(Patient, Patient.id == Encounter.patient_id)
            .outerjoin(DischargeType, DischargeType.id == Admission.discharge_type_id)
            .outerjoin(Department, Department.id == Encounter.department_id)
            .where(
                Admission.discharged_at.is_not(None),
                func.date(Admission.discharged_at) >= start.isoformat(),
                func.date(Admission.discharged_at) <= end.isoformat(),
            )
            .order_by(Admission.discharged_at)
        )
        return list((await self.session.execute(stmt)).all())

    async def vaccination_rows(self, start: date, end: date) -> list[tuple]:
        stmt = (
            select(Vaccination, Vaccine, Patient)
            .join(Vaccine, Vaccine.id == Vaccination.vaccine_id)
            .join(Patient, Patient.id == Vaccination.patient_id)
            .where(
                Vaccination.administered_on >= start,
                Vaccination.administered_on <= end,
            )
            .order_by(Vaccination.administered_on)
        )
        return list((await self.session.execute(stmt)).all())

    async def er_rows(self, start: date, end: date) -> list[tuple]:
        stmt = (
            select(ErAccess, Patient)
            .join(Patient, Patient.id == ErAccess.patient_id)
            .where(
                func.date(ErAccess.registered_at) >= start.isoformat(),
                func.date(ErAccess.registered_at) <= end.isoformat(),
            )
            .order_by(ErAccess.registered_at)
        )
        return list((await self.session.execute(stmt)).all())

    async def morbidity_rows(self, start: date, end: date) -> list[tuple]:
        stmt = (
            select(Diagnosis, Encounter, Patient)
            .join(Encounter, Encounter.id == Diagnosis.encounter_id)
            .join(Patient, Patient.id == Encounter.patient_id)
            .where(
                func.date(Diagnosis.diagnosed_at) >= start.isoformat(),
                func.date(Diagnosis.diagnosed_at) <= end.isoformat(),
            )
            .order_by(Diagnosis.diagnosed_at)
        )
        return list((await self.session.execute(stmt)).all())

    async def primary_diagnoses(self, admission_ids: list[str]) -> dict[str, Diagnosis]:
        if not admission_ids:
            return {}
        stmt = (
            select(Admission.id, Diagnosis)
            .join(Encounter, Encounter.id == Admission.encounter_id)
            .join(Diagnosis, Diagnosis.encounter_id == Encounter.id)
            .where(
                Admission.id.in_(admission_ids),
                Diagnosis.kind == "PRIMARY",
            )
            .order_by(Diagnosis.diagnosed_at)
        )
        rows = (await self.session.execute(stmt)).all()
        return {admission_id: diagnosis for admission_id, diagnosis in rows}


class NotificationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(self, notification: MandatoryNotification) -> MandatoryNotification:
        self.session.add(notification)
        await self.session.flush()
        return notification

    async def get(self, notification_id: str) -> MandatoryNotification | None:
        return await self.session.get(MandatoryNotification, notification_id)

    async def list(
        self,
        *,
        kind: str | None,
        status: str | None,
        patient_id: str | None,
        limit: int,
    ) -> list[MandatoryNotification]:
        stmt = select(MandatoryNotification)
        if kind:
            stmt = stmt.where(MandatoryNotification.kind == kind)
        if status:
            stmt = stmt.where(MandatoryNotification.status == status)
        if patient_id:
            stmt = stmt.where(MandatoryNotification.patient_id == patient_id)
        stmt = stmt.order_by(MandatoryNotification.notified_at.desc()).limit(limit)
        return list((await self.session.scalars(stmt)).all())


class DeadlineRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(self, deadline: ComplianceDeadline) -> ComplianceDeadline:
        self.session.add(deadline)
        await self.session.flush()
        return deadline

    async def get(self, deadline_id: str) -> ComplianceDeadline | None:
        return await self.session.get(ComplianceDeadline, deadline_id)

    async def for_reference(self, kind: str, reference_id: str) -> ComplianceDeadline | None:
        return await self.session.scalar(
            select(ComplianceDeadline).where(
                ComplianceDeadline.kind == kind,
                ComplianceDeadline.reference_id == reference_id,
            )
        )

    async def list(
        self, *, status: str | None, kind: str | None, limit: int
    ) -> list[ComplianceDeadline]:
        stmt = select(ComplianceDeadline)
        if status:
            stmt = stmt.where(ComplianceDeadline.status == status)
        if kind:
            stmt = stmt.where(ComplianceDeadline.kind == kind)
        stmt = stmt.order_by(ComplianceDeadline.due_at).limit(limit)
        return list((await self.session.scalars(stmt)).all())


class ArchiveRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add_item(self, item: ArchiveItem) -> ArchiveItem:
        self.session.add(item)
        await self.session.flush()
        return item

    async def get_item(self, item_id: str) -> ArchiveItem | None:
        return await self.session.get(ArchiveItem, item_id)

    async def latest_document_artifact(
        self, document_id: str
    ) -> tuple[DocumentArtifact, ClinicalDocument] | None:
        row = await self.session.execute(
            select(DocumentArtifact, ClinicalDocument)
            .join(
                DocumentVersion, DocumentVersion.id == DocumentArtifact.document_version_id
            )
            .join(ClinicalDocument, ClinicalDocument.id == DocumentVersion.document_id)
            .where(ClinicalDocument.id == document_id)
            .order_by(DocumentArtifact.generated_at.desc())
            .limit(1)
        )
        found = row.first()
        return (found[0], found[1]) if found else None

    async def list_items(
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
        stmt = select(ArchiveItem)
        if patient_id:
            stmt = stmt.where(ArchiveItem.patient_id == patient_id)
        if category:
            stmt = stmt.where(ArchiveItem.category == category)
        if status:
            stmt = stmt.where(ArchiveItem.status == status)
        if query:
            stmt = stmt.where(ArchiveItem.title.like(f"%{query.strip()}%"))
        if tag:
            stmt = stmt.join(
                ArchiveItemTag, ArchiveItemTag.archive_item_id == ArchiveItem.id
            ).join(ArchiveTag, ArchiveTag.id == ArchiveItemTag.tag_id)
            stmt = stmt.where(ArchiveTag.code == tag).distinct()
        if cursor:
            stmt = stmt.where(ArchiveItem.created_at < (
                select(ArchiveItem.created_at).where(ArchiveItem.id == cursor).scalar_subquery()
            ))
        stmt = stmt.order_by(ArchiveItem.created_at.desc()).limit(limit)
        return list((await self.session.scalars(stmt)).all())

    async def tags(self) -> list[ArchiveTag]:
        return list(
            (await self.session.scalars(select(ArchiveTag).order_by(ArchiveTag.code))).all()
        )

    async def tag(self, tag_id: str) -> ArchiveTag | None:
        return await self.session.get(ArchiveTag, tag_id)

    async def tag_by_code(self, code: str) -> ArchiveTag | None:
        return await self.session.scalar(select(ArchiveTag).where(ArchiveTag.code == code))

    async def add_tag(self, tag: ArchiveTag) -> ArchiveTag:
        self.session.add(tag)
        await self.session.flush()
        return tag

    async def item_tags(self, item_id: str) -> list[ArchiveTag]:
        stmt = (
            select(ArchiveTag)
            .join(ArchiveItemTag, ArchiveItemTag.tag_id == ArchiveTag.id)
            .where(ArchiveItemTag.archive_item_id == item_id)
            .order_by(ArchiveTag.code)
        )
        return list((await self.session.scalars(stmt)).all())

    async def link_tag(self, item_id: str, tag_id: str) -> None:
        exists = await self.session.scalar(
            select(ArchiveItemTag).where(
                ArchiveItemTag.archive_item_id == item_id,
                ArchiveItemTag.tag_id == tag_id,
            )
        )
        if exists is None:
            self.session.add(ArchiveItemTag(archive_item_id=item_id, tag_id=tag_id))
            await self.session.flush()

    async def rules(self) -> list[RetentionRule]:
        return list(
            (
                await self.session.scalars(
                    select(RetentionRule).order_by(RetentionRule.category)
                )
            ).all()
        )

    async def rule_by_category(self, category: str) -> RetentionRule | None:
        return await self.session.scalar(
            select(RetentionRule).where(RetentionRule.category == category)
        )

    async def add_rule(self, rule: RetentionRule) -> RetentionRule:
        self.session.add(rule)
        await self.session.flush()
        return rule

    async def due_items(self, today: date, limit: int = 500) -> list[ArchiveItem]:
        stmt = (
            select(ArchiveItem)
            .where(
                ArchiveItem.status.in_(("ACTIVE", "ARCHIVED", "PENDING_DISPOSAL")),
                ArchiveItem.retain_until.is_not(None),
                ArchiveItem.retain_until <= today,
            )
            .order_by(ArchiveItem.retain_until)
            .limit(limit)
        )
        return list((await self.session.scalars(stmt)).all())

    async def user(self, user_id: str) -> User | None:
        return await self.session.get(User, user_id)


__all__ = [
    "ArchiveRepository",
    "DeadlineRepository",
    "FlowRepository",
    "NotificationRepository",
    "ProtocolRepository",
]
