# SPDX-License-Identifier: AGPL-3.0-or-later
"""Repository di documenti e modulistica (nessun commit, ADR-03)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from opencare.db.models import (
    ClinicalDocument,
    DocumentArtifact,
    DocumentSignature,
    DocumentTemplate,
    DocumentTemplateVersion,
    DocumentVersion,
    Encounter,
    ErAccess,
    Organization,
    Patient,
    SignatureCapture,
    User,
)

_DATETIME_COLUMNS = ("created_at", "updated_at", "generated_at", "captured_at", "signed_at")


def _normalize_row(row: dict) -> dict:
    for key in _DATETIME_COLUMNS:
        value = row.get(key)
        if isinstance(value, str) and value:
            row[key] = datetime.fromisoformat(value)
    return row


class DocumentRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # -- modelli ----------------------------------------------------------
    async def templates(self) -> list[DocumentTemplate]:
        return list(
            (
                await self.session.scalars(
                    select(DocumentTemplate).order_by(DocumentTemplate.code)
                )
            ).all()
        )

    async def template(self, template_id: str) -> DocumentTemplate | None:
        return await self.session.get(DocumentTemplate, template_id)

    async def template_by_code(self, code: str) -> DocumentTemplate | None:
        return await self.session.scalar(
            select(DocumentTemplate).where(DocumentTemplate.code == code)
        )

    async def add_template(self, template: DocumentTemplate) -> DocumentTemplate:
        self.session.add(template)
        await self.session.flush()
        return template

    async def template_version(
        self, template_id: str, version_no: int
    ) -> DocumentTemplateVersion | None:
        return await self.session.scalar(
            select(DocumentTemplateVersion).where(
                DocumentTemplateVersion.template_id == template_id,
                DocumentTemplateVersion.version_no == version_no,
            )
        )

    async def template_version_by_id(
        self, version_id: str | None
    ) -> DocumentTemplateVersion | None:
        if not version_id:
            return None
        return await self.session.get(DocumentTemplateVersion, version_id)

    async def template_versions(
        self, template_id: str
    ) -> list[DocumentTemplateVersion]:
        return list(
            (
                await self.session.scalars(
                    select(DocumentTemplateVersion)
                    .where(DocumentTemplateVersion.template_id == template_id)
                    .order_by(DocumentTemplateVersion.version_no)
                )
            ).all()
        )

    async def next_template_version_no(self, template_id: str) -> int:
        value = await self.session.scalar(
            select(func.max(DocumentTemplateVersion.version_no)).where(
                DocumentTemplateVersion.template_id == template_id
            )
        )
        return int(value or 0) + 1

    async def add_template_version(
        self, version: DocumentTemplateVersion
    ) -> DocumentTemplateVersion:
        self.session.add(version)
        await self.session.flush()
        return version

    # -- documenti --------------------------------------------------------
    async def get(self, document_id: str) -> ClinicalDocument | None:
        return await self.session.get(ClinicalDocument, document_id)

    async def add_document(self, document: ClinicalDocument) -> ClinicalDocument:
        self.session.add(document)
        await self.session.flush()
        return document

    async def get_patient(self, patient_id: str) -> Patient | None:
        return await self.session.get(Patient, patient_id)

    async def get_organization(self, organization_id: str) -> Organization | None:
        return await self.session.get(Organization, organization_id)

    async def get_encounter(self, encounter_id: str) -> Encounter | None:
        return await self.session.get(Encounter, encounter_id)

    async def get_er_access(self, access_id: str) -> ErAccess | None:
        return await self.session.get(ErAccess, access_id)

    async def get_user(self, user_id: str) -> User | None:
        return await self.session.get(User, user_id)

    async def list_documents(
        self,
        *,
        patient_id: str | None = None,
        encounter_id: str | None = None,
        kind: str | None = None,
        status: str | None = None,
        protocol: str | None = None,
        from_ts: datetime | None = None,
        to_ts: datetime | None = None,
        cursor: str | None = None,
        limit: int = 25,
    ) -> list[dict]:
        clauses = ["1 = 1"]
        params: dict[str, object] = {"limit": limit}
        if patient_id:
            clauses.append("d.patient_id = :patient_id")
            params["patient_id"] = patient_id
        if encounter_id:
            clauses.append("d.encounter_id = :encounter_id")
            params["encounter_id"] = encounter_id
        if kind:
            clauses.append("d.kind = :kind")
            params["kind"] = kind
        if status:
            clauses.append("d.status = :status")
            params["status"] = status
        if protocol:
            clauses.append("d.protocol_number LIKE :protocol")
            params["protocol"] = f"%{protocol}%"
        if from_ts:
            clauses.append("d.created_at >= :from_ts")
            params["from_ts"] = from_ts
        if to_ts:
            clauses.append("d.created_at < :to_ts")
            params["to_ts"] = to_ts
        if cursor:
            clauses.append("d.id < :cursor")
            params["cursor"] = cursor
        result = await self.session.execute(
            text(
                f"""
                SELECT d.id, d.patient_id, d.encounter_id, d.er_access_id, d.kind,
                       d.status, d.template_version_id, d.protocol_number,
                       d.current_version_id, d.created_at,
                       p.chart_number, p.last_name, p.first_name,
                       v.version_no
                FROM clinical_documents d
                JOIN patients p ON p.id = d.patient_id
                LEFT JOIN document_versions v ON v.id = d.current_version_id
                WHERE {' AND '.join(clauses)}
                ORDER BY d.id DESC
                LIMIT :limit
                """
            ),
            params,
        )
        return [_normalize_row(dict(row)) for row in result.mappings()]

    async def versions(self, document_id: str) -> list[DocumentVersion]:
        return list(
            (
                await self.session.scalars(
                    select(DocumentVersion)
                    .where(DocumentVersion.document_id == document_id)
                    .order_by(DocumentVersion.version_no)
                )
            ).all()
        )

    async def version(
        self, document_id: str, version_no: int
    ) -> DocumentVersion | None:
        return await self.session.scalar(
            select(DocumentVersion).where(
                DocumentVersion.document_id == document_id,
                DocumentVersion.version_no == version_no,
            )
        )

    async def version_by_id(self, version_id: str | None) -> DocumentVersion | None:
        if not version_id:
            return None
        return await self.session.get(DocumentVersion, version_id)

    async def next_version_no(self, document_id: str) -> int:
        value = await self.session.scalar(
            select(func.max(DocumentVersion.version_no)).where(
                DocumentVersion.document_id == document_id
            )
        )
        return int(value or 0) + 1

    async def add_version(self, version: DocumentVersion) -> DocumentVersion:
        self.session.add(version)
        await self.session.flush()
        return version

    async def signature(self, version_id: str) -> DocumentSignature | None:
        return await self.session.scalar(
            select(DocumentSignature).where(
                DocumentSignature.document_version_id == version_id
            )
        )

    async def add_signature(self, signature: DocumentSignature) -> DocumentSignature:
        self.session.add(signature)
        await self.session.flush()
        return signature

    async def artifact(
        self, version_id: str, kind: str = "PDF"
    ) -> DocumentArtifact | None:
        return await self.session.scalar(
            select(DocumentArtifact)
            .where(
                DocumentArtifact.document_version_id == version_id,
                DocumentArtifact.kind == kind,
            )
            # Gli artefatti sono append-only: l'ultimo è la resa corrente
            # (la firma aggiunge una nuova riga, non riscrive quella emessa).
            .order_by(
                DocumentArtifact.generated_at.desc(), DocumentArtifact.id.desc()
            )
            .limit(1)
            .order_by(DocumentArtifact.generated_at.desc())
        )

    async def add_artifact(self, artifact: DocumentArtifact) -> DocumentArtifact:
        self.session.add(artifact)
        await self.session.flush()
        return artifact

    async def capture(self, capture_id: str) -> SignatureCapture | None:
        return await self.session.get(SignatureCapture, capture_id)

    async def add_capture(self, capture: SignatureCapture) -> SignatureCapture:
        self.session.add(capture)
        await self.session.flush()
        return capture

    async def next_protocol(self, year: int) -> int:
        from opencare.repositories.patients import PatientRepository

        return await PatientRepository(self.session).next_number(
            "DOCUMENT", year, "DOC"
        )
