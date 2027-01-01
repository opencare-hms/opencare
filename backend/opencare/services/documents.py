# SPDX-License-Identifier: AGPL-3.0-or-later
"""Casi d'uso di documenti clinici e modulistica (docs/04 §7).

I modelli sono versionati: un documento resta legato alla versione di modello
con cui è nato. L'emissione assegna il protocollo e congela l'HTML; la firma
registra l'hash e archivia il PDF. Le rettifiche sono nuove versioni che non
toccano quella firmata.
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
from opencare.core.pdf import SimplePdfRenderer, html_to_text
from opencare.core.templating import (
    AVAILABLE_VARIABLES,
    check_required_variables,
    render_document_html,
)
from opencare.core.timeutil import utcnow
from opencare.db.models import (
    ClinicalDocument,
    DocumentArtifact,
    DocumentSignature,
    DocumentTemplate,
    DocumentTemplateVersion,
    DocumentVersion,
    Patient,
    ProtocolEntry,
    SignatureCapture,
    User,
)
from opencare.domain import enums
from opencare.domain.actor import Actor
from opencare.domain.clinical_extras import render_extras_html
from opencare.domain.documents import (
    check_document_transition,
    compute_document_hash,
    decode_capture,
    format_protocol,
    require_reason,
    validate_signature,
)
from opencare.repositories.documents import DocumentRepository
from opencare.services.audit import AuditService

PDF_RENDERER = SimplePdfRenderer()

_KIND_CATALOG: tuple[tuple[str, str, str], ...] = (
    ("CONSENT", "documents.kind.consent", "CONSENT"),
    ("DISCHARGE_LETTER", "documents.kind.discharge_letter", "CLINICAL"),
    ("SICK_LEAVE", "documents.kind.sick_leave", "ADMINISTRATIVE"),
    ("REFERRAL", "documents.kind.referral", "CLINICAL"),
    ("TRANSFER", "documents.kind.transfer", "CLINICAL"),
    ("OTHER", "documents.kind.other", "ADMINISTRATIVE"),
)

DEMO_DOCUMENT_TEMPLATES: tuple[dict[str, Any], ...] = (
    {
        "code": "CONSENSO_INFORMATO",
        "name_key": "documents.template.consent",
        "category": "CONSENT",
        "language": "it",
        "body": (
            "<h1>Consenso informato</h1>"
            "<p>Il/La sottoscritto/a <strong>{{ patient.full_name }}</strong>, "
            "nato/a il {{ patient.birth_date }} a {{ patient.birth_place }}, "
            "cartella {{ patient.chart_number }}, dichiara di aver ricevuto "
            "informazioni comprensibili su natura, rischi e alternative della "
            "prestazione <strong>{{ data.procedure }}</strong>.</p>"
            "<p>Presta il proprio consenso consapevole all'esecuzione.</p>"
            "<p>Data: {{ today }} — Presidio: {{ organization.name }}</p>"
        ),
        "variables": [
            {
                "key": "procedure",
                "label_key": "documents.field.procedure",
                "type": "text",
                "required": True,
            },
            {
                "key": "risks_explained",
                "label_key": "documents.field.risks",
                "type": "boolean",
            },
        ],
    },
    {
        "code": "CERTIFICATO_MALATTIA",
        "name_key": "documents.template.sick_leave",
        "category": "ADMINISTRATIVE",
        "language": "it",
        "body": (
            "<h1>Certificato di malattia</h1>"
            "<p>Si certifica che <strong>{{ patient.full_name }}</strong> "
            "(cartella {{ patient.chart_number }}) è affetto/a da "
            "<strong>{{ data.diagnosis }}</strong> e necessita di "
            "{{ data.days }} giorni di riposo dal {{ today }}.</p>"
            "<p>Documento {{ document.number }}.</p>"
        ),
        "variables": [
            {
                "key": "diagnosis",
                "label_key": "documents.field.diagnosis",
                "type": "text",
                "required": True,
            },
            {
                "key": "days",
                "label_key": "documents.field.days",
                "type": "integer",
                "required": True,
            },
        ],
    },
    {
        "code": "LETTERA_DIMISSIONE",
        "name_key": "documents.template.discharge_letter",
        "category": "CLINICAL",
        "language": "it",
        "body": (
            "<h1>Lettera di dimissione</h1>"
            "<p>Paziente: <strong>{{ patient.full_name }}</strong> — cartella "
            "{{ patient.chart_number }}.</p>"
            "<h2>Decorso</h2><p>{{ data.course }}</p>"
            "<h2>Terapia consigliata</h2><p>{{ data.therapy }}</p>"
        ),
        "variables": [
            {
                "key": "course",
                "label_key": "documents.field.course",
                "type": "text",
                "required": True,
            },
            {
                "key": "therapy",
                "label_key": "documents.field.therapy",
                "type": "text",
                "required": True,
            },
        ],
    },
    {
        "code": "TRASFERIMENTO_STRUTTURA",
        "name_key": "documents.template.transfer",
        "category": "CLINICAL",
        "language": "it",
        "body": (
            "<h1>Richiesta di trasferimento</h1>"
            "<p>Paziente <strong>{{ patient.full_name }}</strong> trasferito/a "
            "presso <strong>{{ data.destination }}</strong> per "
            "{{ data.reason }}.</p>"
            "<p>Documento {{ document.number }}, del {{ today }}.</p>"
        ),
        "variables": [
            {
                "key": "destination",
                "label_key": "documents.field.destination",
                "type": "text",
                "required": True,
            },
            {
                "key": "reason",
                "label_key": "documents.field.reason",
                "type": "text",
                "required": True,
            },
        ],
    },
)


@dataclass(frozen=True)
class DocumentDetail:
    document: ClinicalDocument
    patient: Patient
    version: DocumentVersion | None
    versions: list[DocumentVersion]
    template_version: DocumentTemplateVersion | None = None
    signature: DocumentSignature | None = None
    artifact: DocumentArtifact | None = None


class DocumentService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self.session = session
        self.settings = settings
        self.repo = DocumentRepository(session)
        self.audit = AuditService(session)
        self.store = ArtifactStore(settings.artifact_dir)

    # -- modelli ----------------------------------------------------------
    async def list_templates(self) -> list[tuple[DocumentTemplate, list[DocumentTemplateVersion]]]:
        return [
            (template, await self.repo.template_versions(template.id))
            for template in await self.repo.templates()
        ]

    async def template(self, template_id: str) -> DocumentTemplate:
        template = await self.repo.template(template_id)
        if template is None:
            raise AppError(404, "document.template_not_found", {"id": template_id})
        return template

    async def create_template(
        self, *, actor: Actor, data: Mapping[str, Any]
    ) -> DocumentTemplate:
        code = str(data.get("code") or "").strip().upper()
        if not code:
            raise AppError(422, "document.template_code_required")
        if await self.repo.template_by_code(code) is not None:
            raise AppError(409, "document.template_code_taken", {"code": code})
        category = str(data.get("category") or "CLINICAL").upper()
        if category not in enums.DOCUMENT_TEMPLATE_CATEGORIES:
            raise AppError(422, "document.template_category_invalid", {"category": category})
        language = str(data.get("language") or "it").lower()[:8]
        template = DocumentTemplate(
            code=code,
            name_key=str(data.get("name_key") or f"documents.template.{code.lower()}"),
            category=category,
            language=language,
            active=bool(data.get("active", True)),
        )
        await self.repo.add_template(template)
        await self.audit.record(
            action="document_template.created",
            entity="document_template",
            entity_id=template.id,
            actor=actor,
            reason=code,
        )
        await self.session.commit()
        return template

    async def add_template_version(
        self,
        *,
        actor: Actor,
        template_id: str,
        data: Mapping[str, Any],
    ) -> DocumentTemplateVersion:
        template = await self.template(template_id)
        body = str(data.get("body_jinja") or "").strip()
        if len(body) < 20:
            raise AppError(422, "document.template_body_required", {"min_length": 20})
        variables = data.get("variables") or []
        if not isinstance(variables, list):
            raise AppError(422, "document.template_variables_invalid")
        version = DocumentTemplateVersion(
            template_id=template.id,
            version_no=await self.repo.next_template_version_no(template.id),
            body_jinja=body,
            variables_schema_json=json.dumps(
                {"variables": variables}, ensure_ascii=False, sort_keys=True
            ),
            header_html=_text(data.get("header_html")),
            footer_html=_text(data.get("footer_html")),
            logo_path=_text(data.get("logo_path")),
            published=False,
            created_by=actor.user_id or "",
        )
        await self.repo.add_template_version(version)
        await self.audit.record(
            action="document_template.version_created",
            entity="document_template",
            entity_id=template.id,
            actor=actor,
            reason=f"version={version.version_no}",
        )
        await self.session.commit()
        return version

    async def publish_template_version(
        self, *, actor: Actor, template_id: str, version_no: int
    ) -> DocumentTemplateVersion:
        template = await self.template(template_id)
        version = await self.repo.template_version(template.id, version_no)
        if version is None:
            raise AppError(404, "document.template_version_not_found", {"version": version_no})
        version.published = True
        template.current_version_id = version.id
        template.active = True
        await self.session.flush()
        await self.audit.record(
            action="document_template.published",
            entity="document_template",
            entity_id=template.id,
            actor=actor,
            reason=f"version={version.version_no}",
        )
        await self.session.commit()
        return version

    async def preview_template(
        self, *, template_id: str, data: Mapping[str, Any] | None, version_no: int | None
    ) -> str:
        template = await self.template(template_id)
        if version_no is not None:
            version = await self.repo.template_version(template.id, version_no)
        else:
            version = await self.repo.template_version_by_id(template.current_version_id)
            if version is None:
                versions = await self.repo.template_versions(template.id)
                version = versions[-1] if versions else None
        if version is None:
            raise AppError(404, "document.template_version_not_found")
        variables = _variables(version)
        sample = {
            str(var["key"]): var.get("example") or "valore di esempio"
            for var in variables
        }
        sample.update(dict(data or {}))
        context = _context(
            patient=None,
            organization_name=self.settings.organization_name,
            document_number="DOC-ANTEPRIMA",
            kind="OTHER",
            data=sample,
            today=utcnow().date().isoformat(),
        )
        return render_document_html(
            body=version.body_jinja,
            header=version.header_html,
            footer=version.footer_html,
            language=template.language,
            title=template.name_key,
            context=context,
        )

    async def variables(self) -> list[dict[str, str]]:
        return [dict(item) for item in AVAILABLE_VARIABLES]

    # -- documenti --------------------------------------------------------
    async def create(self, *, actor: Actor, data: Mapping[str, Any]) -> DocumentDetail:
        patient = await self._patient(str(data.get("patient_id") or ""))
        encounter = await self._encounter(data.get("encounter_id"), patient.id)
        access = await self._er_access(data.get("er_access_id"), patient.id)
        template = await self._template_from(data)
        template_version = await self._template_version(
            template, data.get("template_version_id")
        )
        kind = str(data.get("kind") or "OTHER").upper()
        if kind not in enums.DOCUMENT_KINDS:
            raise AppError(422, "document.kind_invalid", {"kind": kind})
        payload = _dict(data.get("data"))
        check_required_variables(_variables(template_version), payload)
        document = ClinicalDocument(
            patient_id=patient.id,
            encounter_id=encounter.id if encounter else None,
            er_access_id=access.id if access else None,
            kind=kind,
            status="DRAFT",
            template_version_id=template_version.id,
            created_by=actor.user_id or "",
        )
        await self.repo.add_document(document)
        version = await self._new_version(
            document,
            template=template,
            template_version=template_version,
            payload=payload,
            author_id=actor.user_id or "",
            status="DRAFT",
        )
        document.current_version_id = version.id
        await self.session.flush()
        await self.audit.record(
            action="document.created",
            entity="clinical_document",
            entity_id=document.id,
            patient_id=patient.id,
            actor=actor,
            reason=f"{template.code} v{template_version.version_no}",
        )
        await self.session.commit()
        return await self._detail(document)

    async def list_documents(self, **filters: Any) -> list[dict]:
        return await self.repo.list_documents(**filters)

    async def detail(self, *, actor: Actor, document_id: str) -> DocumentDetail:
        document = await self._document_or_404(document_id)
        detail = await self._detail(document)
        await self.audit.record(
            action="document.viewed",
            entity="clinical_document",
            entity_id=document.id,
            patient_id=document.patient_id,
            actor=actor,
        )
        await self.session.commit()
        return detail

    async def versions(self, document_id: str) -> list[DocumentVersion]:
        document = await self._document_or_404(document_id)
        return await self.repo.versions(document.id)

    async def new_version(
        self, *, actor: Actor, document_id: str, data: Mapping[str, Any]
    ) -> DocumentVersion:
        document = await self._document_or_404(document_id)
        current = await self._current(document)
        if current.status == "DRAFT":
            status = "DRAFT"
            reason = None
        elif current.status == "SIGNED":
            status = "RECTIFIED"
            reason = require_reason(data.get("reason"), minimum=20)
        else:
            raise AppError(409, "document.version_not_editable", {"status": current.status})
        template_version = await self.repo.template_version_by_id(
            document.template_version_id
        )
        if template_version is None:
            raise AppError(500, "document.template_version_missing")
        template = await self.template(template_version.template_id)
        payload = _dict(data.get("data"))
        check_required_variables(_variables(template_version), payload)
        version = await self._new_version(
            document,
            template=template,
            template_version=template_version,
            payload=payload,
            author_id=actor.user_id or "",
            status=status,
            reason=reason,
        )
        document.current_version_id = version.id
        document.status = status
        await self.session.flush()
        if status == "RECTIFIED":
            await self._archive_pdf(document, version, signature=None)
        await self.audit.record(
            action="document.version_created"
            if status == "DRAFT"
            else "document.rectified",
            entity="clinical_document",
            entity_id=document.id,
            patient_id=document.patient_id,
            actor=actor,
            reason=f"version={version.version_no}",
        )
        await self.session.commit()
        return version

    async def issue(self, *, actor: Actor, document_id: str) -> DocumentDetail:
        document = await self._document_or_404(document_id)
        version = await self._current(document)
        check_document_transition(version.status, "ISSUED")
        if not document.protocol_number:
            year = utcnow().year
            number = await self.repo.next_protocol(year)
            document.protocol_number = format_protocol(year, number)
        version.status = "ISSUED"
        document.status = "ISSUED"
        await self.session.flush()
        if document.protocol_number:
            year_text, number_text = document.protocol_number.rsplit("-", 2)[-2:]
            self.session.add(
                ProtocolEntry(
                    scope="DOCUMENT",
                    year=int(year_text),
                    number=int(number_text),
                    formatted_number=document.protocol_number,
                    document_kind=document.kind,
                    document_id=document.id,
                    patient_id=document.patient_id,
                    registered_at=utcnow(),
                    registered_by=actor.user_id or "",
                )
            )
            await self.session.flush()
        await self._archive_pdf(document, version, signature=None)
        await self.audit.record(
            action="document.issued",
            entity="clinical_document",
            entity_id=document.id,
            patient_id=document.patient_id,
            actor=actor,
            reason=f"{document.protocol_number} version={version.version_no}",
            after_hash=version.body_hash,
        )
        await self.session.commit()
        return await self._detail(document)

    async def sign(
        self,
        *,
        actor: Actor,
        document_id: str,
        signature_method: str = "SIMPLE",
        capture_id: str | None = None,
    ) -> tuple[DocumentSignature, DocumentArtifact]:
        document = await self._document_or_404(document_id)
        version = await self._current(document)
        if await self.repo.signature(version.id) is not None:
            raise AppError(409, "document.already_signed")
        validate_signature(
            status=version.status,
            signature_method=signature_method,
            body_hash=version.body_hash,
            content_hash=compute_document_hash(version.rendered_html_enc or ""),
        )
        capture = await self._capture(capture_id, document.patient_id)
        signature = DocumentSignature(
            document_version_id=version.id,
            signature_method=signature_method.upper(),
            signer_id=actor.user_id or "",
            signer_role=actor.role,
            document_hash=version.body_hash,
            hash_algorithm="SHA-256",
            signed_at=utcnow(),
            capture_id=capture.id if capture else None,
            ip=actor.ip,
        )
        await self.repo.add_signature(signature)
        version.status = "SIGNED"
        document.status = "SIGNED"
        await self.session.flush()
        signed_artifact = await self._archive_pdf(document, version, signature=signature)
        await self.audit.record(
            action="document.signed",
            entity="clinical_document",
            entity_id=document.id,
            patient_id=document.patient_id,
            actor=actor,
            reason=f"{document.protocol_number} hash={version.body_hash[:16]}",
            after_hash=version.body_hash,
        )
        await self.session.commit()
        return signature, signed_artifact

    async def cancel(
        self, *, actor: Actor, document_id: str, reason: str | None
    ) -> DocumentVersion:
        document = await self._document_or_404(document_id)
        version = await self._current(document)
        if version.status == "SIGNED":
            raise AppError(409, "document.signed_cannot_be_cancelled")
        check_document_transition(version.status, "CANCELLED")
        cleaned = require_reason(reason, minimum=10)
        version.status = "CANCELLED"
        document.status = "CANCELLED"
        await self.session.flush()
        await self.audit.record(
            action="document.cancelled",
            entity="clinical_document",
            entity_id=document.id,
            patient_id=document.patient_id,
            actor=actor,
            reason=cleaned[:300],
        )
        await self.session.commit()
        return version

    async def pdf(
        self, document_id: str, version_no: int | None = None
    ) -> tuple[bytes, DocumentArtifact]:
        document = await self._document_or_404(document_id)
        if version_no is None:
            version = await self._current(document)
        else:
            version = await self.repo.version(document.id, version_no)
            if version is None:
                raise AppError(404, "document.version_not_found", {"version": version_no})
        artifact = await self.repo.artifact(version.id)
        if artifact is None:
            raise AppError(404, "document.artifact_not_found", {"version": version.version_no})
        data = self.store.read(artifact.storage_path)
        if len(data) != artifact.size_bytes:
            raise AppError(500, "document.artifact_corrupted", {"id": artifact.id})
        return data, artifact

    async def capture_signature(
        self, *, actor: Actor, document_id: str, data: Mapping[str, Any]
    ) -> SignatureCapture:
        document = await self._document_or_404(document_id)
        image = decode_capture(str(data.get("image_base64") or ""))
        capture = SignatureCapture(
            patient_id=document.patient_id,
            captured_at=utcnow(),
            captured_by=actor.user_id or "",
            device_info=_text(data.get("device_info")),
        )
        path, digest = self.store.save(
            folder="captures",
            name=f"capture-{document.patient_id}-{utcnow().strftime('%Y%m%d%H%M%S')}",
            data=image,
            extension="png",
        )
        capture.image_path = path
        capture.sha256 = digest
        await self.repo.add_capture(capture)
        await self.audit.record(
            action="document.signature_captured",
            entity="clinical_document",
            entity_id=document.id,
            patient_id=document.patient_id,
            actor=actor,
            reason=f"sha256={digest[:16]}",
        )
        await self.session.commit()
        return capture

    def catalog(self) -> list[dict[str, str]]:
        return [
            {"kind": kind, "name_key": name_key, "category": category}
            for kind, name_key, category in _KIND_CATALOG
        ]

    # -- interni ----------------------------------------------------------
    async def _new_version(
        self,
        document: ClinicalDocument,
        *,
        template: DocumentTemplate,
        template_version: DocumentTemplateVersion,
        payload: dict[str, Any],
        author_id: str,
        status: str,
        reason: str | None = None,
    ) -> DocumentVersion:
        patient = await self._patient(document.patient_id)
        html = render_document_html(
            body=template_version.body_jinja,
            header=template_version.header_html,
            footer=template_version.footer_html,
            language=template.language,
            title=template.name_key,
            context=_context(
                patient=patient,
                organization_name=self.settings.organization_name,
                document_number=document.protocol_number or "",
                kind=document.kind,
                data=payload,
                today=utcnow().date().isoformat(),
            ),
        )
        extras_html = render_extras_html(payload)
        if extras_html:
            html = html.replace("</body>", f"{extras_html}\n</body>", 1)
        version = DocumentVersion(
            document_id=document.id,
            version_no=await self.repo.next_version_no(document.id),
            body_hash=compute_document_hash(html),
            status=status,
            author_id=author_id,
        )
        version.rendered_html_enc = html
        version.data_json_enc = json.dumps(payload, sort_keys=True, ensure_ascii=False)
        version.rectification_reason_enc = reason
        return await self.repo.add_version(version)

    async def _archive_pdf(
        self,
        document: ClinicalDocument,
        version: DocumentVersion,
        *,
        signature: DocumentSignature | None,
    ) -> DocumentArtifact:
        patient = await self._patient(document.patient_id)
        author = await self.repo.get_user(version.author_id)
        signer = await self.repo.get_user(signature.signer_id) if signature else None
        lines = [
            f"Paziente: {patient.last_name} {patient.first_name}",
            f"Cartella: {patient.chart_number}",
            f"Protocollo: {document.protocol_number or 'non assegnato'}",
            f"Tipo: {document.kind} — versione {version.version_no}",
            f"Autore: {_user_name(author)}",
            f"Hash SHA-256: {version.body_hash}",
        ]
        if signature and signer:
            lines.append(
                f"Firmato da {_user_name(signer)} ({signature.signature_method}) "
                f"il {signature.signed_at.isoformat(timespec='seconds')}"
            )
        if version.rectification_reason_enc:
            lines.append(f"Rettifica: {version.rectification_reason_enc}")
        lines.append("")
        lines.extend(html_to_text(version.rendered_html_enc or ""))
        data = PDF_RENDERER.render(
            title=f"Documento {document.kind}",
            lines=lines,
            footer=f"OpenCare — {patient.chart_number}",
        )
        path, digest = self.store.save(
            folder="documents",
            name=f"document-{document.id}-v{version.version_no}",
            data=data,
        )
        artifact = DocumentArtifact(
            document_version_id=version.id,
            kind="PDF",
            storage_path=path,
            sha256=digest,
            size_bytes=len(data),
            generated_at=utcnow(),
            renderer=PDF_RENDERER.name,
        )
        await self.repo.add_artifact(artifact)
        return artifact

    async def _detail(self, document: ClinicalDocument) -> DocumentDetail:
        patient = await self._patient(document.patient_id)
        version = await self.repo.version_by_id(document.current_version_id)
        signature = await self.repo.signature(version.id) if version else None
        artifact = await self.repo.artifact(version.id) if version else None
        return DocumentDetail(
            document=document,
            patient=patient,
            version=version,
            versions=await self.repo.versions(document.id),
            template_version=await self.repo.template_version_by_id(
                document.template_version_id
            ),
            signature=signature,
            artifact=artifact,
        )

    async def _template_from(self, data: Mapping[str, Any]) -> DocumentTemplate:
        if data.get("template_id"):
            return await self.template(str(data["template_id"]))
        code = str(data.get("template_code") or "").strip().upper()
        template = await self.repo.template_by_code(code) if code else None
        if template is None:
            raise AppError(422, "document.template_required")
        return template

    async def _template_version(
        self, template: DocumentTemplate, version_id: Any
    ) -> DocumentTemplateVersion:
        if not template.active:
            raise AppError(409, "document.template_inactive")
        if version_id:
            version = await self.repo.template_version_by_id(str(version_id))
            if version is None or version.template_id != template.id:
                raise AppError(404, "document.template_version_not_found")
        else:
            version = await self.repo.template_version_by_id(template.current_version_id)
        if version is None or not version.published:
            raise AppError(409, "document.template_not_published", {"code": template.code})
        return version

    async def _patient(self, patient_id: str) -> Patient:
        if not patient_id:
            raise AppError(422, "document.patient_required")
        patient = await self.repo.get_patient(patient_id)
        if patient is None:
            raise AppError(404, "patient.not_found", {"patient_id": patient_id})
        if patient.status != "ACTIVE":
            raise AppError(409, "patient.record_not_editable", {"status": patient.status})
        return patient

    async def _encounter(self, encounter_id: Any, patient_id: str):
        cleaned = _text(encounter_id)
        if not cleaned:
            return None
        encounter = await self.repo.get_encounter(cleaned)
        if encounter is None:
            raise AppError(404, "document.encounter_not_found", {"id": cleaned})
        if encounter.patient_id != patient_id:
            raise AppError(409, "document.encounter_patient_mismatch")
        return encounter

    async def _er_access(self, access_id: Any, patient_id: str):
        cleaned = _text(access_id)
        if not cleaned:
            return None
        access = await self.repo.get_er_access(cleaned)
        if access is None:
            raise AppError(404, "document.er_access_not_found", {"id": cleaned})
        if access.patient_id != patient_id:
            raise AppError(409, "document.er_access_patient_mismatch")
        return access

    async def _capture(
        self, capture_id: str | None, patient_id: str
    ) -> SignatureCapture | None:
        cleaned = _text(capture_id)
        if not cleaned:
            return None
        capture = await self.repo.capture(cleaned)
        if capture is None:
            raise AppError(404, "document.capture_not_found", {"id": cleaned})
        if capture.patient_id != patient_id:
            raise AppError(409, "document.capture_patient_mismatch")
        return capture

    async def _document_or_404(self, document_id: str) -> ClinicalDocument:
        document = await self.repo.get(document_id)
        if document is None:
            raise AppError(404, "document.not_found", {"id": document_id})
        return document

    async def _current(self, document: ClinicalDocument) -> DocumentVersion:
        version = await self.repo.version_by_id(document.current_version_id)
        if version is None:
            raise AppError(500, "document.current_version_missing")
        return version


def _variables(version: DocumentTemplateVersion) -> list[dict[str, Any]]:
    try:
        schema = json.loads(version.variables_schema_json or "{}")
    except ValueError:
        return []
    raw = schema.get("variables") if isinstance(schema, dict) else None
    return [item for item in (raw or []) if isinstance(item, dict) and item.get("key")]


def _context(
    *,
    patient: Patient | None,
    organization_name: str,
    document_number: str,
    kind: str,
    data: Mapping[str, Any],
    today: str,
) -> dict[str, Any]:
    patient_values = {
        "chart_number": patient.chart_number if patient else "CART-ANTEPRIMA",
        "last_name": patient.last_name if patient else "Rossi",
        "first_name": patient.first_name if patient else "Mario",
        "full_name": f"{patient.last_name} {patient.first_name}".strip()
        if patient
        else "Mario Rossi",
        "birth_date": patient.birth_date.isoformat()
        if patient and patient.birth_date
        else "1970-01-01",
        "sex": patient.sex if patient else "M",
        "birth_place": patient.birth_place or "" if patient else "Siracusa",
        "fiscal_code": patient.fiscal_code or "" if patient else "",
    }
    return {
        "patient": patient_values,
        "organization": {"name": organization_name},
        "document": {"number": document_number, "kind": kind},
        "today": today,
        "data": dict(data),
    }


def _user_name(user: User | None) -> str:
    return user.full_name if user else "utente"


def _text(value: Any) -> str | None:
    if value in (None, ""):
        return None
    cleaned = str(value).strip()
    return cleaned or None


def _dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


__all__ = ["DEMO_DOCUMENT_TEMPLATES", "DocumentDetail", "DocumentService"]
