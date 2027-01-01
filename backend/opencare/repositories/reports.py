# SPDX-License-Identifier: AGPL-3.0-or-later
"""Repository della refertazione (nessun commit, ADR-03)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from opencare.db.models import (
    Encounter,
    Patient,
    Report,
    ReportArtifact,
    ReportDelivery,
    ReportSignature,
    ReportTemplate,
    ReportVersion,
    User,
)

_DATETIME_COLUMNS = (
    "created_at",
    "updated_at",
    "generated_at",
    "delivered_at",
    "signed_at",
)


def _normalize_row(row: dict) -> dict:
    for key in _DATETIME_COLUMNS:
        value = row.get(key)
        if isinstance(value, str) and value:
            row[key] = datetime.fromisoformat(value)
    return row


class ReportRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def templates(self) -> list[ReportTemplate]:
        return list(
            (
                await self.session.scalars(
                    select(ReportTemplate)
                    .where(ReportTemplate.active.is_(True))
                    .order_by(ReportTemplate.code)
                )
            ).all()
        )

    async def template(self, template_id: str) -> ReportTemplate | None:
        return await self.session.get(ReportTemplate, template_id)

    async def get(self, report_id: str) -> Report | None:
        return await self.session.get(Report, report_id)

    async def by_source(self, source_type: str, source_id: str) -> Report | None:
        return await self.session.scalar(
            select(Report).where(
                Report.source_type == source_type,
                Report.source_id == source_id,
            )
        )

    async def add_report(self, report: Report) -> Report:
        self.session.add(report)
        await self.session.flush()
        return report

    async def get_patient(self, patient_id: str) -> Patient | None:
        return await self.session.get(Patient, patient_id)

    async def get_encounter(self, encounter_id: str) -> Encounter | None:
        return await self.session.get(Encounter, encounter_id)

    async def get_user(self, user_id: str) -> User | None:
        return await self.session.get(User, user_id)

    async def list_reports(
        self,
        *,
        patient_id: str | None = None,
        encounter_id: str | None = None,
        kind: str | None = None,
        status: str | None = None,
        from_ts: datetime | None = None,
        to_ts: datetime | None = None,
        cursor: str | None = None,
        limit: int = 25,
    ) -> list[dict]:
        clauses = ["1 = 1"]
        params: dict[str, object] = {"limit": limit}
        if patient_id:
            clauses.append("r.patient_id = :patient_id")
            params["patient_id"] = patient_id
        if encounter_id:
            clauses.append("r.encounter_id = :encounter_id")
            params["encounter_id"] = encounter_id
        if kind:
            clauses.append("r.kind = :kind")
            params["kind"] = kind
        if status:
            clauses.append("r.status = :status")
            params["status"] = status
        if from_ts:
            clauses.append("r.created_at >= :from_ts")
            params["from_ts"] = from_ts
        if to_ts:
            clauses.append("r.created_at < :to_ts")
            params["to_ts"] = to_ts
        if cursor:
            clauses.append("r.id < :cursor")
            params["cursor"] = cursor
        result = await self.session.execute(
            text(
                f"""
                SELECT r.id, r.patient_id, r.encounter_id, r.kind, r.status,
                       r.template_id, r.current_version_id, r.created_at,
                       p.chart_number, p.last_name, p.first_name, p.sex, p.birth_date,
                       v.version_no, v.icd10_code
                FROM reports r
                JOIN patients p ON p.id = r.patient_id
                LEFT JOIN report_versions v ON v.id = r.current_version_id
                WHERE {' AND '.join(clauses)}
                ORDER BY r.id DESC
                LIMIT :limit
                """
            ),
            params,
        )
        return [_normalize_row(dict(row)) for row in result.mappings()]

    async def versions(self, report_id: str) -> list[ReportVersion]:
        return list(
            (
                await self.session.scalars(
                    select(ReportVersion)
                    .where(ReportVersion.report_id == report_id)
                    .order_by(ReportVersion.version_no)
                )
            ).all()
        )

    async def version(self, report_id: str, version_no: int) -> ReportVersion | None:
        return await self.session.scalar(
            select(ReportVersion).where(
                ReportVersion.report_id == report_id,
                ReportVersion.version_no == version_no,
            )
        )

    async def version_by_id(self, version_id: str | None) -> ReportVersion | None:
        if not version_id:
            return None
        return await self.session.get(ReportVersion, version_id)

    async def current_version(self, report: Report) -> ReportVersion | None:
        return await self.version_by_id(report.current_version_id)

    async def next_version_no(self, report_id: str) -> int:
        value = await self.session.scalar(
            select(func.max(ReportVersion.version_no)).where(
                ReportVersion.report_id == report_id
            )
        )
        return int(value or 0) + 1

    async def add_version(self, version: ReportVersion) -> ReportVersion:
        self.session.add(version)
        await self.session.flush()
        return version

    async def signature(self, version_id: str) -> ReportSignature | None:
        return await self.session.scalar(
            select(ReportSignature).where(
                ReportSignature.report_version_id == version_id
            )
        )

    async def add_signature(self, signature: ReportSignature) -> ReportSignature:
        self.session.add(signature)
        await self.session.flush()
        return signature

    async def artifact(self, version_id: str, kind: str = "PDF") -> ReportArtifact | None:
        return await self.session.scalar(
            select(ReportArtifact)
            .where(
                ReportArtifact.report_version_id == version_id,
                ReportArtifact.kind == kind,
            )
            .order_by(ReportArtifact.generated_at.desc())
        )

    async def add_artifact(self, artifact: ReportArtifact) -> ReportArtifact:
        self.session.add(artifact)
        await self.session.flush()
        return artifact

    async def deliveries(self, report_id: str) -> list[ReportDelivery]:
        return list(
            (
                await self.session.scalars(
                    select(ReportDelivery)
                    .where(ReportDelivery.report_id == report_id)
                    .order_by(ReportDelivery.delivered_at.desc())
                )
            ).all()
        )

    async def add_delivery(self, delivery: ReportDelivery) -> ReportDelivery:
        self.session.add(delivery)
        await self.session.flush()
        return delivery
