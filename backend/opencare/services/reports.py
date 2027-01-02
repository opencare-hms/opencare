# SPDX-License-Identifier: AGPL-3.0-or-later
"""Casi d'uso della refertazione.

Ogni modifica è una nuova versione con hash SHA-256 calcolato sul payload
canonico. La firma è registrata in ``report_signatures`` e produce un PDF
archiviato con lo stesso hash; dopo la firma la versione è immutabile anche a
livello di database. Addendum e annullamento non cancellano nulla.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from opencare.core.artifacts import ArtifactStore
from opencare.core.config import Settings
from opencare.core.errors import AppError
from opencare.core.pdf import SimplePdfRenderer, render_report_lines
from opencare.core.timeutil import utcnow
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
from opencare.domain import enums
from opencare.domain.actor import Actor
from opencare.domain.reports import (
    check_report_transition,
    compute_body_hash,
    require_reason,
    sections_from_content,
    validate_addendum,
    validate_for_signature,
    validate_submit,
)
from opencare.repositories.reports import ReportRepository
from opencare.services.audit import AuditService

PDF_RENDERER = SimplePdfRenderer()

DEMO_TEMPLATES: tuple[tuple[str, str, str, str, list[dict[str, Any]]], ...] = (
    (
        "RAD_DEFAULT",
        "reports.template.radiology",
        "RADIOLOGIA",
        "RADIOLOGY",
        [
            {"key": "findings", "label_key": "reports.field.findings", "type": "text"},
            {"key": "conclusion", "label_key": "reports.field.conclusion", "type": "text"},
        ],
    ),
    (
        "LAB_DEFAULT",
        "reports.template.laboratory",
        "LABORATORIO",
        "LABORATORY",
        [
            {"key": "results", "label_key": "reports.field.results", "type": "text"},
        ],
    ),
    (
        "PS_DEFAULT",
        "reports.template.er",
        "PRONTO SOCCORSO",
        "ER",
        [
            {"key": "anamnesis", "label_key": "reports.field.anamnesis", "type": "text"},
            {"key": "objective", "label_key": "reports.field.objective", "type": "text"},
            {"key": "therapy", "label_key": "reports.field.therapy", "type": "text"},
        ],
    ),
    (
        "DIM_DEFAULT",
        "reports.template.discharge",
        "DEGENZA",
        "DISCHARGE",
        [
            {"key": "course", "label_key": "reports.field.course", "type": "text"},
            {"key": "therapy", "label_key": "reports.field.therapy", "type": "text"},
        ],
    ),
)


@dataclass(frozen=True)
class ReportDetail:
    report: Report
    patient: Patient
    version: ReportVersion | None
    versions: list[ReportVersion]
    signature: ReportSignature | None = None
    artifact: ReportArtifact | None = None


class ReportService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self.session = session
        self.settings = settings
        self.repo = ReportRepository(session)
        self.audit = AuditService(session)
        self.store = ArtifactStore(settings.artifact_dir)

    # -- modelli ----------------------------------------------------------
    async def list_templates(self) -> list[ReportTemplate]:
        return await self.repo.templates()

    async def template(self, template_id: str) -> ReportTemplate:
        template = await self.repo.template(template_id)
        if template is None:
            raise AppError(404, "report.template_not_found", {"id": template_id})
        return template

    # -- referti ----------------------------------------------------------
    async def create(
        self, *, actor: Actor, data: Mapping[str, Any]
    ) -> ReportDetail:
        patient = await self._patient(str(data.get("patient_id") or ""))
        encounter = await self._encounter(data.get("encounter_id"), patient.id)
        template = None
        if data.get("template_id"):
            template = await self.template(str(data["template_id"]))
            if not template.active:
                raise AppError(409, "report.template_inactive")
        kind = str(data.get("kind") or (template.kind if template else "GENERAL")).upper()
        if kind not in enums.REPORT_KINDS:
            raise AppError(422, "report.kind_invalid", {"kind": kind})
        content = _content(data.get("content"))
        plain_text = _text(data.get("plain_text"))
        diagnosis = _text(data.get("diagnosis"))
        icd10 = _text(data.get("icd10_code"))
        report = Report(
            patient_id=patient.id,
            encounter_id=encounter.id if encounter else None,
            kind=kind,
            template_id=template.id if template else None,
            status="DRAFT",
            created_by=actor.user_id or "",
        )
        await self.repo.add_report(report)
        version = ReportVersion(
            report_id=report.id,
            version_no=1,
            status="DRAFT",
            body_hash=compute_body_hash(
                content=content,
                plain_text=plain_text,
                diagnosis=diagnosis,
                icd10_code=icd10,
            ),
            icd10_code=icd10,
            author_id=actor.user_id or "",
        )
        version.content_json_enc = json.dumps(content, sort_keys=True, ensure_ascii=False)
        version.plain_text_enc = plain_text
        version.diagnosis_enc = diagnosis
        await self.repo.add_version(version)
        report.current_version_id = version.id
        await self.session.flush()
        await self.audit.record(
            action="report.created",
            entity="report",
            entity_id=report.id,
            patient_id=patient.id,
            actor=actor,
            reason=f"kind={kind}",
        )
        await self.session.commit()
        return await self._detail(report)

    async def list_reports(self, **filters: Any) -> list[dict]:
        return await self.repo.list_reports(**filters)

    async def detail(self, *, actor: Actor, report_id: str) -> ReportDetail:
        report = await self._report_or_404(report_id)
        detail = await self._detail(report)
        await self.audit.record(
            action="report.viewed",
            entity="report",
            entity_id=report.id,
            patient_id=report.patient_id,
            actor=actor,
        )
        await self.session.commit()
        return detail

    async def versions(self, report_id: str) -> list[ReportVersion]:
        report = await self._report_or_404(report_id)
        return await self.repo.versions(report.id)

    async def version(self, report_id: str, version_no: int) -> ReportVersion:
        report = await self._report_or_404(report_id)
        version = await self.repo.version(report.id, version_no)
        if version is None:
            raise AppError(404, "report.version_not_found", {"version": version_no})
        return version

    async def new_version(
        self, *, actor: Actor, report_id: str, data: Mapping[str, Any]
    ) -> ReportVersion:
        report = await self._report_or_404(report_id)
        self._ensure_not_mirrored(report)
        current = await self._current(report)
        if current.status not in ("DRAFT", "RECTIFIED"):
            raise AppError(409, "report.version_not_editable", {"status": current.status})
        content = _content(data.get("content"))
        plain_text = _text(data.get("plain_text"))
        diagnosis = _text(data.get("diagnosis"))
        icd10 = _text(data.get("icd10_code"))
        if not content and not plain_text:
            raise AppError(422, "report.content_required", {"min_length": 10})
        version = ReportVersion(
            report_id=report.id,
            version_no=await self.repo.next_version_no(report.id),
            status="DRAFT",
            body_hash=compute_body_hash(
                content=content,
                plain_text=plain_text,
                diagnosis=diagnosis,
                icd10_code=icd10,
            ),
            icd10_code=icd10,
            author_id=actor.user_id or "",
        )
        version.content_json_enc = json.dumps(content, sort_keys=True, ensure_ascii=False)
        version.plain_text_enc = plain_text
        version.diagnosis_enc = diagnosis
        await self.repo.add_version(version)
        report.current_version_id = version.id
        report.status = "DRAFT"
        await self.session.flush()
        await self.audit.record(
            action="report.version_created",
            entity="report",
            entity_id=report.id,
            patient_id=report.patient_id,
            actor=actor,
            reason=f"version={version.version_no}",
        )
        await self.session.commit()
        return version

    async def patch_version(
        self,
        *,
        actor: Actor,
        report_id: str,
        version_no: int,
        data: Mapping[str, Any],
    ) -> ReportVersion:
        report = await self._report_or_404(report_id)
        self._ensure_not_mirrored(report)
        version = await self._current_version(report, version_no)
        if version.status != "DRAFT":
            raise AppError(409, "report.version_immutable", {"status": version.status})
        content = _content(data["content"]) if "content" in data else _load_content(version)
        plain_text = (
            _text(data.get("plain_text"))
            if "plain_text" in data
            else version.plain_text_enc
        )
        diagnosis = (
            _text(data.get("diagnosis"))
            if "diagnosis" in data
            else version.diagnosis_enc
        )
        icd10 = (
            _text(data.get("icd10_code"))
            if "icd10_code" in data
            else version.icd10_code
        )
        version.content_json_enc = json.dumps(content, sort_keys=True, ensure_ascii=False)
        version.plain_text_enc = plain_text
        version.diagnosis_enc = diagnosis
        version.icd10_code = icd10
        version.body_hash = compute_body_hash(
            content=content,
            plain_text=plain_text,
            diagnosis=diagnosis,
            icd10_code=icd10,
        )
        await self.session.flush()
        await self.audit.record(
            action="report.version_updated",
            entity="report",
            entity_id=report.id,
            patient_id=report.patient_id,
            actor=actor,
            reason=f"version={version.version_no}",
        )
        await self.session.commit()
        return version

    async def submit(
        self, *, actor: Actor, report_id: str, version_no: int
    ) -> ReportVersion:
        report = await self._report_or_404(report_id)
        self._ensure_not_mirrored(report)
        version = await self._current_version(report, version_no)
        check_report_transition(version.status, "IN_VALIDATION")
        validate_submit(
            content=_load_content(version), plain_text=version.plain_text_enc
        )
        version.status = "IN_VALIDATION"
        report.status = "IN_VALIDATION"
        await self.session.flush()
        await self.audit.record(
            action="report.submitted",
            entity="report",
            entity_id=report.id,
            patient_id=report.patient_id,
            actor=actor,
            reason=f"version={version.version_no}",
        )
        await self.session.commit()
        return version

    async def return_to_draft(
        self, *, actor: Actor, report_id: str, version_no: int, reason: str | None
    ) -> ReportVersion:
        report = await self._report_or_404(report_id)
        self._ensure_not_mirrored(report)
        version = await self._current_version(report, version_no)
        check_report_transition(version.status, "DRAFT")
        cleaned = require_reason(reason, minimum=10)
        version.status = "DRAFT"
        report.status = "DRAFT"
        await self.session.flush()
        await self.audit.record(
            action="report.returned",
            entity="report",
            entity_id=report.id,
            patient_id=report.patient_id,
            actor=actor,
            reason=cleaned[:300],
        )
        await self.session.commit()
        return version

    async def validate(
        self, *, actor: Actor, report_id: str, version_no: int
    ) -> ReportVersion:
        report = await self._report_or_404(report_id)
        self._ensure_not_mirrored(report)
        version = await self._current_version(report, version_no)
        check_report_transition(version.status, "VALIDATED")
        if (
            self.settings.report_require_distinct_validator
            and actor.user_id == version.author_id
        ):
            raise AppError(409, "report.validator_must_differ")
        version.status = "VALIDATED"
        report.status = "VALIDATED"
        await self.session.flush()
        await self.audit.record(
            action="report.validated",
            entity="report",
            entity_id=report.id,
            patient_id=report.patient_id,
            actor=actor,
            reason=f"version={version.version_no}",
        )
        await self.session.commit()
        return version

    async def sign(
        self,
        *,
        actor: Actor,
        report_id: str,
        version_no: int,
        signature_method: str = "SIMPLE",
    ) -> tuple[ReportSignature, ReportArtifact]:
        report = await self._report_or_404(report_id)
        self._ensure_not_mirrored(report)
        version = await self._current_version(report, version_no)
        existing = await self.repo.signature(version.id)
        if existing is not None or version.status in ("SIGNED", "RECTIFIED"):
            raise AppError(409, "report.already_signed")
        artifact = await self.repo.artifact(version.id)
        validate_for_signature(
            status=version.status,
            signature_method=signature_method.upper(),
            body_hash=version.body_hash,
            artifact_hash=artifact.sha256 if artifact else None,
        )
        now = utcnow()
        signature = ReportSignature(
            report_version_id=version.id,
            signature_method=signature_method.upper(),
            signer_id=actor.user_id or "",
            signer_role=actor.role,
            document_hash=version.body_hash,
            hash_algorithm="SHA-256",
            signed_at=now,
            ip=actor.ip,
        )
        await self.repo.add_signature(signature)
        version.status = "SIGNED"
        report.status = "SIGNED"
        await self.session.flush()
        signed_artifact = await self._archive_pdf(
            report, version, signature=signature, folder="reports"
        )
        await self.audit.record(
            action="report.signed",
            entity="report",
            entity_id=report.id,
            patient_id=report.patient_id,
            actor=actor,
            reason=f"version={version.version_no} hash={version.body_hash[:16]}",
            after_hash=version.body_hash,
        )
        await self.session.commit()
        return signature, signed_artifact

    async def addendum(
        self, *, actor: Actor, report_id: str, version_no: int, data: Mapping[str, Any]
    ) -> ReportVersion:
        report = await self._report_or_404(report_id)
        self._ensure_not_mirrored(report)
        current = await self._current_version(report, version_no)
        reason = validate_addendum(
            current_status=current.status, reason=data.get("reason")
        )
        content = _content(data.get("content"))
        plain_text = _text(data.get("plain_text"))
        diagnosis = _text(data.get("diagnosis")) or current.diagnosis_enc
        icd10 = _text(data.get("icd10_code")) or current.icd10_code
        if not content and not plain_text:
            raise AppError(422, "report.content_required", {"min_length": 10})
        version = ReportVersion(
            report_id=report.id,
            version_no=await self.repo.next_version_no(report.id),
            status="RECTIFIED",
            addendum_of_version_id=current.id,
            body_hash=compute_body_hash(
                content=content,
                plain_text=plain_text,
                diagnosis=diagnosis,
                icd10_code=icd10,
            ),
            icd10_code=icd10,
            author_id=actor.user_id or "",
        )
        version.content_json_enc = json.dumps(content, sort_keys=True, ensure_ascii=False)
        version.plain_text_enc = plain_text
        version.diagnosis_enc = diagnosis
        version.rectification_reason_enc = reason
        await self.repo.add_version(version)
        report.current_version_id = version.id
        report.status = "RECTIFIED"
        await self.session.flush()
        await self._archive_pdf(report, version, signature=None, folder="reports")
        await self.audit.record(
            action="report.addendum_created",
            entity="report",
            entity_id=report.id,
            patient_id=report.patient_id,
            actor=actor,
            reason=f"version={version.version_no} of={current.version_no}",
        )
        await self.session.commit()
        return version

    async def cancel(
        self,
        *,
        actor: Actor,
        report_id: str,
        version_no: int,
        reason: str | None,
    ) -> ReportVersion:
        report = await self._report_or_404(report_id)
        self._ensure_not_mirrored(report)
        version = await self._current_version(report, version_no)
        if version.status == "SIGNED":
            raise AppError(409, "report.signed_cannot_be_cancelled")
        check_report_transition(version.status, "CANCELLED")
        cleaned = require_reason(reason, minimum=10)
        version.status = "CANCELLED"
        report.status = "CANCELLED"
        await self.session.flush()
        await self.audit.record(
            action="report.cancelled",
            entity="report",
            entity_id=report.id,
            patient_id=report.patient_id,
            actor=actor,
            reason=cleaned[:300],
        )
        await self.session.commit()
        return version

    async def pdf(
        self, report_id: str, version_no: int | None = None
    ) -> tuple[bytes, ReportArtifact]:
        report = await self._report_or_404(report_id)
        if version_no is None:
            version = await self._current(report)
        else:
            version = await self.version(report.id, version_no)
        artifact = await self.repo.artifact(version.id)
        if artifact is None:
            raise AppError(404, "report.artifact_not_found", {"version": version.version_no})
        data = self.store.read(artifact.storage_path)
        if len(data) != artifact.size_bytes:
            raise AppError(500, "report.artifact_corrupted", {"id": artifact.id})
        return data, artifact

    async def verify(self, report_id: str, version_no: int) -> dict[str, Any]:
        report = await self._report_or_404(report_id)
        version = await self.version(report.id, version_no)
        content = _load_content(version)
        recomputed = compute_body_hash(
            content=content,
            plain_text=version.plain_text_enc,
            diagnosis=version.diagnosis_enc,
            icd10_code=version.icd10_code,
        )
        signature = await self.repo.signature(version.id)
        artifact = await self.repo.artifact(version.id)
        artifact_hash = None
        if artifact is not None:
            artifact_hash = self.store.digest(artifact.storage_path)
        return {
            "report_id": report.id,
            "version_no": version.version_no,
            "status": version.status,
            "stored_hash": version.body_hash,
            "recomputed_hash": recomputed,
            "hash_matches": recomputed == version.body_hash,
            "signature_hash_matches": signature.document_hash == version.body_hash
            if signature
            else None,
            "artifact_sha256": artifact_hash,
            "artifact_matches": artifact_hash == artifact.sha256
            if artifact and artifact_hash
            else None,
            "signed_at": signature.signed_at if signature else None,
            "signer_id": signature.signer_id if signature else None,
        }

    async def deliver(
        self, *, actor: Actor, report_id: str, data: Mapping[str, Any]
    ) -> ReportDelivery:
        report = await self._report_or_404(report_id)
        if report.status not in ("SIGNED", "RECTIFIED"):
            raise AppError(409, "report.not_signed", {"status": report.status})
        version = await self._current(report)
        channel = str(data.get("channel") or "").upper()
        if channel not in enums.DELIVERY_CHANNELS:
            raise AppError(422, "report.delivery_channel_invalid", {"channel": channel})
        delivery = ReportDelivery(
            report_id=report.id,
            report_version_id=version.id,
            channel=channel,
            delivered_at=utcnow(),
            delivered_by=actor.user_id or "",
            acknowledgement=_text(data.get("acknowledgement")),
        )
        delivery.recipient_enc = _text(data.get("recipient"))
        await self.repo.add_delivery(delivery)
        await self.audit.record(
            action="report.delivered",
            entity="report",
            entity_id=report.id,
            patient_id=report.patient_id,
            actor=actor,
            reason=channel,
        )
        await self.session.commit()
        return delivery

    async def deliveries(self, report_id: str) -> list[ReportDelivery]:
        report = await self._report_or_404(report_id)
        return await self.repo.deliveries(report.id)

    async def preview(self, *, data: Mapping[str, Any]) -> bytes:
        content = _content(data.get("content"))
        plain_text = _text(data.get("plain_text")) or ""
        template = None
        if data.get("template_id"):
            template = await self.template(str(data["template_id"]))
        title = f"Anteprima referto — {template.code}" if template else "Anteprima referto"
        lines = render_report_lines(
            patient_name="Paziente di esempio",
            chart_number="CART-ANTEPRIMA",
            kind=template.kind if template else "GENERAL",
            version_no=0,
            author="Anteprima",
            created_at=utcnow().isoformat(timespec="seconds"),
            sections=sections_from_content(content),
            plain_text=plain_text,
            diagnosis=_text(data.get("diagnosis")),
            icd10_code=_text(data.get("icd10_code")),
            body_hash="anteprima",
            signature=None,
        )
        return PDF_RENDERER.render(title=title, lines=lines, footer="OpenCare — anteprima")

    # -- interni ----------------------------------------------------------
    async def _detail(self, report: Report) -> ReportDetail:
        patient = await self._patient(report.patient_id)
        version = await self.repo.current_version(report)
        signature = await self.repo.signature(version.id) if version else None
        artifact = await self.repo.artifact(version.id) if version else None
        return ReportDetail(
            report=report,
            patient=patient,
            version=version,
            versions=await self.repo.versions(report.id),
            signature=signature,
            artifact=artifact,
        )

    async def _archive_pdf(
        self,
        report: Report,
        version: ReportVersion,
        *,
        signature: ReportSignature | None,
        folder: str,
    ) -> ReportArtifact:
        patient = await self._patient(report.patient_id)
        author = await self.repo.get_user(version.author_id)
        signer = await self.repo.get_user(signature.signer_id) if signature else None
        lines = render_report_lines(
            patient_name=f"{patient.last_name} {patient.first_name}".strip(),
            chart_number=patient.chart_number,
            kind=report.kind,
            version_no=version.version_no,
            author=_user_name(author),
            created_at=version.created_at.isoformat(timespec="seconds")
            if version.created_at
            else utcnow().isoformat(timespec="seconds"),
            sections=sections_from_content(_load_content(version)),
            plain_text=version.plain_text_enc or "",
            diagnosis=version.diagnosis_enc,
            icd10_code=version.icd10_code,
            body_hash=version.body_hash,
            signature=(
                f"{_user_name(signer)} ({signature.signature_method}) "
                f"il {signature.signed_at.isoformat(timespec='seconds')}"
                if signature and signer
                else ("addendum non firmato" if version.status == "RECTIFIED" else None)
            ),
        )
        data = PDF_RENDERER.render(
            title=f"Referto {report.kind} — versione {version.version_no}",
            lines=lines,
            footer=f"OpenCare — {patient.chart_number}",
        )
        path, digest = self.store.save(
            folder=folder, name=f"report-{report.id}-v{version.version_no}", data=data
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

    async def _patient(self, patient_id: str) -> Patient:
        if not patient_id:
            raise AppError(422, "report.patient_required")
        patient = await self.repo.get_patient(patient_id)
        if patient is None:
            raise AppError(404, "patient.not_found", {"patient_id": patient_id})
        if patient.status != "ACTIVE":
            raise AppError(409, "patient.record_not_editable", {"status": patient.status})
        return patient

    async def _encounter(self, encounter_id: Any, patient_id: str) -> Encounter | None:
        cleaned = _text(encounter_id)
        if not cleaned:
            return None
        encounter = await self.repo.get_encounter(cleaned)
        if encounter is None:
            raise AppError(404, "report.encounter_not_found", {"id": cleaned})
        if encounter.patient_id != patient_id:
            raise AppError(409, "report.encounter_patient_mismatch")
        return encounter

    @staticmethod
    def _ensure_not_mirrored(report: Report) -> None:
        """Un referto copiato da Radiologia o PS si modifica solo dalla fonte."""
        if report.source_type:
            raise AppError(
                409, "report.mirrored_source", {"source_type": report.source_type}
            )

    async def _report_or_404(self, report_id: str) -> Report:
        report = await self.repo.get(report_id)
        if report is None:
            raise AppError(404, "report.not_found", {"id": report_id})
        return report

    async def _current(self, report: Report) -> ReportVersion:
        version = await self.repo.current_version(report)
        if version is None:
            raise AppError(500, "report.current_version_missing")
        return version

    async def _current_version(
        self, report: Report, version_no: int
    ) -> ReportVersion:
        version = await self.repo.version(report.id, version_no)
        if version is None:
            raise AppError(404, "report.version_not_found", {"version": version_no})
        if version.id != report.current_version_id:
            raise AppError(
                409,
                "report.version_not_current",
                {"current": version_no},
            )
        return version


def _user_name(user: User | None) -> str:
    return user.full_name if user else "utente"


def _text(value: Any) -> str | None:
    if value in (None, ""):
        return None
    cleaned = str(value).strip()
    return cleaned or None


def _content(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    if isinstance(value, str) and value.strip():
        try:
            parsed = json.loads(value)
        except ValueError:
            return {"text": value}
        return parsed if isinstance(parsed, dict) else {"text": value}
    return {}


def _load_content(version: ReportVersion) -> dict[str, Any]:
    return _content(version.content_json_enc)


__all__ = ["DEMO_TEMPLATES", "ReportDetail", "ReportService"]
