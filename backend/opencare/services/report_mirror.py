# SPDX-License-Identifier: AGPL-3.0-or-later
"""Riporta nel registro referti i referti di radiologia e di pronto soccorso.

Il referto radiologico (``radiology_reports``) e il verbale di chiusura del PS
(``er_closures``) restano le fonti di verità. Questo servizio ne crea una copia
nel registro generale ``reports`` collegata con ``source_type``/``source_id``,
così compare nella pagina "Referti" con versioni, firma e PDF.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from opencare.core.artifacts import ArtifactStore
from opencare.core.config import Settings
from opencare.core.ids import new_ulid
from opencare.core.pdf import SimplePdfRenderer, render_report_lines
from opencare.core.timeutil import utcnow
from opencare.db.models import (
    Patient,
    Report,
    ReportArtifact,
    ReportSignature,
    ReportVersion,
    User,
)
from opencare.domain.actor import Actor
from opencare.domain.reports import compute_body_hash, sections_from_content
from opencare.repositories.reports import ReportRepository

PDF_RENDERER = SimplePdfRenderer()


def _load_content(version: ReportVersion | None) -> dict[str, Any]:
    if version is None or not version.content_json_enc:
        return {}
    try:
        parsed = json.loads(version.content_json_enc)
    except ValueError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _user_name(user: User | None) -> str:
    return user.full_name if user else "utente"


class ReportMirror:
    """Crea e aggiorna il referto del registro generale per una fonte esterna."""

    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self.session = session
        self.settings = settings
        self.repo = ReportRepository(session)
        self.store = ArtifactStore(settings.artifact_dir)

    async def content(self, source_type: str, source_id: str) -> dict[str, Any]:
        report = await self.repo.by_source(source_type, source_id)
        if report is None:
            return {}
        return _load_content(await self.repo.current_version(report))

    async def upsert(
        self,
        *,
        actor: Actor,
        patient_id: str,
        encounter_id: str | None,
        kind: str,
        source_type: str,
        source_id: str,
        plain_text: str,
        diagnosis: str | None = None,
        icd10_code: str | None = None,
        content: Mapping[str, Any] | None = None,
        signed: bool = False,
        signer_id: str | None = None,
        signer_role: str | None = None,
        addendum: str | None = None,
    ) -> Report:
        text = (plain_text or "").strip()
        report = await self.repo.by_source(source_type, source_id)
        author_id = actor.user_id or signer_id or ""
        now = utcnow()

        if report is None:
            report = Report(
                id=new_ulid(),
                patient_id=patient_id,
                encounter_id=encounter_id,
                kind=kind,
                status="DRAFT",
                created_by=author_id,
                source_type=source_type,
                source_id=source_id,
            )
            await self.repo.add_report(report)
            version = self._new_version(
                report,
                version_no=1,
                status="DRAFT",
                text=text,
                diagnosis=diagnosis,
                icd10_code=icd10_code,
                content=dict(content or {}),
                author_id=author_id,
            )
            await self.repo.add_version(version)
            report.current_version_id = version.id
            await self.session.flush()
        else:
            current = await self.repo.current_version(report)
            stored = _load_content(current)
            merged = dict(stored)
            if content is not None:
                merged.update(dict(content))
            same_text = current is not None and (current.plain_text_enc or "") == text
            same_content = merged == stored

            if addendum:
                version = self._new_version(
                    report,
                    version_no=await self.repo.next_version_no(report.id),
                    status="RECTIFIED",
                    text=f"{text}\n\nAddendum: {addendum}".strip(),
                    diagnosis=diagnosis,
                    icd10_code=icd10_code,
                    content={**merged, "addendum": addendum},
                    author_id=author_id,
                    addendum_of_version_id=current.id if current else None,
                )
                await self.repo.add_version(version)
                report.current_version_id = version.id
                report.status = "RECTIFIED"
                await self.session.flush()
                await self._archive_pdf(report, version, signature=None)
            elif current is None:
                version = self._new_version(
                    report,
                    version_no=1,
                    status="DRAFT",
                    text=text,
                    diagnosis=diagnosis,
                    icd10_code=icd10_code,
                    content=merged,
                    author_id=author_id,
                )
                await self.repo.add_version(version)
                report.current_version_id = version.id
                await self.session.flush()
            elif current.status == "DRAFT":
                if not same_text or not same_content:
                    self._update_version(
                        current,
                        text=text,
                        diagnosis=diagnosis,
                        icd10_code=icd10_code,
                        content=merged,
                    )
                    await self.session.flush()
            elif not same_text or not same_content:
                reason = "aggiornamento automatico dalla fonte"
                version = self._new_version(
                    report,
                    version_no=await self.repo.next_version_no(report.id),
                    status="RECTIFIED",
                    text=text,
                    diagnosis=diagnosis,
                    icd10_code=icd10_code,
                    content=merged,
                    author_id=author_id,
                    addendum_of_version_id=current.id,
                    reason=reason,
                )
                await self.repo.add_version(version)
                report.current_version_id = version.id
                report.status = "RECTIFIED"
                await self.session.flush()
                await self._archive_pdf(report, version, signature=None)

        if signed:
            current = await self.repo.current_version(report)
            if current is not None and current.status == "DRAFT":
                current.status = "SIGNED"
                report.status = "SIGNED"
                signature = ReportSignature(
                    report_version_id=current.id,
                    signature_method="SIMPLE",
                    signer_id=signer_id or author_id,
                    signer_role=signer_role or actor.role,
                    document_hash=current.body_hash,
                    hash_algorithm="SHA-256",
                    signed_at=now,
                )
                await self.repo.add_signature(signature)
                await self.session.flush()
                await self._archive_pdf(report, current, signature=signature)
        await self.session.flush()
        return report

    # -- interni ----------------------------------------------------------
    def _new_version(
        self,
        report: Report,
        *,
        version_no: int,
        status: str,
        text: str,
        diagnosis: str | None,
        icd10_code: str | None,
        content: dict[str, Any],
        author_id: str,
        addendum_of_version_id: str | None = None,
        reason: str | None = None,
    ) -> ReportVersion:
        version = ReportVersion(
            report_id=report.id,
            version_no=version_no,
            status=status,
            body_hash=compute_body_hash(
                content=content,
                plain_text=text,
                diagnosis=diagnosis,
                icd10_code=icd10_code,
            ),
            icd10_code=icd10_code,
            addendum_of_version_id=addendum_of_version_id,
            author_id=author_id,
            created_at=utcnow(),
        )
        version.content_json_enc = json.dumps(
            content, sort_keys=True, ensure_ascii=False
        )
        version.plain_text_enc = text or None
        version.diagnosis_enc = diagnosis
        version.rectification_reason_enc = reason
        return version

    def _update_version(
        self,
        version: ReportVersion,
        *,
        text: str,
        diagnosis: str | None,
        icd10_code: str | None,
        content: dict[str, Any],
    ) -> None:
        version.content_json_enc = json.dumps(
            content, sort_keys=True, ensure_ascii=False
        )
        version.plain_text_enc = text or None
        version.diagnosis_enc = diagnosis
        version.icd10_code = icd10_code
        version.body_hash = compute_body_hash(
            content=content,
            plain_text=text,
            diagnosis=diagnosis,
            icd10_code=icd10_code,
        )

    async def _archive_pdf(
        self,
        report: Report,
        version: ReportVersion,
        *,
        signature: ReportSignature | None,
    ) -> ReportArtifact:
        patient = await self.repo.get_patient(report.patient_id)
        author = await self.repo.get_user(version.author_id)
        signer = await self.repo.get_user(signature.signer_id) if signature else None
        version_no = version.version_no
        lines = render_report_lines(
            patient_name=(
                f"{patient.last_name} {patient.first_name}".strip()
                if patient
                else "paziente"
            ),
            chart_number=patient.chart_number if patient else "",
            kind=report.kind,
            version_no=version_no,
            author=_user_name(author),
            created_at=(
                version.created_at.isoformat(timespec="seconds")
                if version.created_at
                else utcnow().isoformat(timespec="seconds")
            ),
            sections=sections_from_content(_load_content(version)),
            plain_text=version.plain_text_enc or "",
            diagnosis=version.diagnosis_enc,
            icd10_code=version.icd10_code,
            body_hash=version.body_hash,
            signature=(
                f"{_user_name(signer)} ({signature.signature_method}) "
                f"il {signature.signed_at.isoformat(timespec='seconds')}"
                if signature and signer
                else None
            ),
        )
        data = PDF_RENDERER.render(
            title=f"Referto {report.kind} — versione {version_no}",
            lines=lines,
            footer=f"OpenCare — {patient.chart_number if patient else ''}",
        )
        path, digest = self.store.save(
            folder="reports", name=f"report-{report.id}-v{version_no}", data=data
        )
        existing = await self.repo.artifact(version.id)
        if existing is not None:
            existing.storage_path = path
            existing.sha256 = digest
            existing.size_bytes = len(data)
            existing.generated_at = utcnow()
            existing.renderer = PDF_RENDERER.name
            await self.session.flush()
            return existing
        artifact = ReportArtifact(
            report_version_id=version.id,
            kind="PDF",
            storage_path=path,
            sha256=digest,
            size_bytes=len(data),
            generated_at=utcnow(),
            renderer=PDF_RENDERER.name,
        )
        await self.repo.add_artifact(artifact)
        return artifact


__all__ = ["ReportMirror"]
