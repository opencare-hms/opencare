# SPDX-License-Identifier: AGPL-3.0-or-later
"""Casi d'uso del reparto di radiologia.

Il flusso è volutamente lineare e verificabile:

``REQUESTED`` → ``SCHEDULED`` → ``ARRIVED`` → ``IN_PROGRESS`` → ``COMPLETED``
→ ``REPORTED``

Ogni passaggio è un endpoint separato così la worklist del tecnico e quella del
radiologo non si pestano i piedi. Il referto nasce come bozza modificabile e
diventa definitivo solo con la firma, che chiude anche la richiesta. Un repere
critico resta "da comunicare" finché qualcuno non registra a chi è stato
comunicato: è il controllo che in radiologia evita referti critici dimenticati.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from opencare.core.config import Settings
from opencare.core.errors import AppError
from opencare.core.ids import new_ulid
from opencare.core.timeutil import naive_utc, utcnow
from opencare.db.models import (
    RadiologyExam,
    RadiologyReport,
    RadiologyReportTemplate,
    RadiologyRequest,
    RadiologyStudy,
)
from opencare.db.models.radiology import (
    RADIOLOGY_PRIORITIES,
    RADIOLOGY_REQUEST_STATUSES,
)
from opencare.domain import enums
from opencare.domain.actor import Actor
from opencare.domain.clinical_extras import normalize_appointments, normalize_drugs
from opencare.repositories.radiology import OPEN_STATUSES, RadiologyRepository, RequestRow
from opencare.services.audit import AuditService
from opencare.services.orthanc import OrthancClient
from opencare.services.report_mirror import ReportMirror

_TRANSITIONS: dict[str, set[str]] = {
    "REQUESTED": {"SCHEDULED", "ARRIVED", "CANCELLED", "REJECTED"},
    "SCHEDULED": {"ARRIVED", "IN_PROGRESS", "CANCELLED"},
    "ARRIVED": {"IN_PROGRESS", "CANCELLED"},
    "IN_PROGRESS": {"COMPLETED"},
    "COMPLETED": set(),
    "REPORTED": set(),
    "CANCELLED": set(),
    "REJECTED": set(),
}

_ORIGIN_LABELS = {
    "ER": "Pronto soccorso",
    "WARD": "Ricovero",
    "OUTPATIENT": "Ambulatorio",
}

_PRIORITY_LABELS = {"ROUTINE": "Routine", "URGENT": "Urgente", "STAT": "Immediato"}


def _priority_label(priority: str) -> str:
    return _PRIORITY_LABELS.get(priority, priority)


def _minutes_between(start: datetime, end: datetime | None) -> int | None:
    if end is None:
        return None
    return max(0, int((end - start).total_seconds() // 60))


class RadiologyService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self.session = session
        self.settings = settings
        self.repo = RadiologyRepository(session)
        self.audit = AuditService(session)
        self._user_names: dict[str, str | None] = {}

    # -- catalogo ---------------------------------------------------------
    async def list_exams(self, *, active_only: bool = False) -> list[dict[str, Any]]:
        exams = await self.repo.exams(active_only=active_only)
        return [self._exam_out(exam) for exam in exams]

    @staticmethod
    def _exam_out(exam: RadiologyExam) -> dict[str, Any]:
        return {
            "id": exam.id,
            "code": exam.code,
            "name": exam.name,
            "modality": exam.modality,
            "body_part": exam.body_part,
            "contrast_required": exam.contrast_required,
            "duration_minutes": exam.duration_minutes,
            "preparation": exam.preparation_enc,
            "active": exam.active,
        }

    async def create_exam(self, *, actor: Actor, data: Mapping[str, Any]) -> dict[str, Any]:
        code = str(data.get("code") or "").strip().upper()
        if not code:
            raise AppError(422, "radiology.exam_code_required")
        if await self.repo.exam_by_code(code) is not None:
            raise AppError(409, "radiology.exam_exists", {"code": code})
        modality = str(data.get("modality") or "").upper()
        if modality not in enums.IMAGING_MODALITIES:
            raise AppError(422, "imaging.modality_invalid", {"modality": modality})
        exam = RadiologyExam(
            id=new_ulid(),
            code=code,
            name=str(data.get("name") or "").strip(),
            modality=modality,
            body_part=str(data.get("body_part") or "").strip(),
            contrast_required=bool(data.get("contrast_required", False)),
            duration_minutes=int(data.get("duration_minutes") or 15),
            preparation_enc=data.get("preparation") or None,
            active=bool(data.get("active", True)),
        )
        await self.repo.add_exam(exam)
        await self.audit.record(
            action="radiology.exam_created",
            entity="radiology_exam",
            entity_id=exam.id,
            actor=actor,
            reason=f"{modality} {exam.code}",
        )
        await self.session.commit()
        return self._exam_out(exam)

    async def update_exam(
        self, *, actor: Actor, exam_id: str, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        exam = await self.repo.exam(exam_id)
        if exam is None:
            raise AppError(404, "radiology.exam_not_found")
        if "modality" in data and data["modality"] is not None:
            modality = str(data["modality"]).upper()
            if modality not in enums.IMAGING_MODALITIES:
                raise AppError(422, "imaging.modality_invalid", {"modality": modality})
            exam.modality = modality
        for field in ("name", "body_part"):
            if data.get(field):
                setattr(exam, field, str(data[field]).strip())
        if data.get("duration_minutes") is not None:
            exam.duration_minutes = int(data["duration_minutes"])
        if data.get("contrast_required") is not None:
            exam.contrast_required = bool(data["contrast_required"])
        if data.get("active") is not None:
            exam.active = bool(data["active"])
        if "preparation" in data:
            exam.preparation_enc = data["preparation"] or None
        await self.session.flush()
        await self.audit.record(
            action="radiology.exam_updated",
            entity="radiology_exam",
            entity_id=exam.id,
            actor=actor,
        )
        await self.session.commit()
        return self._exam_out(exam)

    # -- modelli di referto ------------------------------------------------
    async def list_report_templates(
        self, *, modality: str | None = None
    ) -> list[dict[str, Any]]:
        rows = await self.repo.report_templates(modality=modality)
        return [await self._template_out(row) for row in rows]

    async def _template_out(
        self, template: RadiologyReportTemplate
    ) -> dict[str, Any]:
        exam = (
            await self.repo.exam(template.exam_id) if template.exam_id else None
        )
        return {
            "id": template.id,
            "name": template.name,
            "modality": template.modality,
            "exam_id": template.exam_id,
            "exam_name": exam.name if exam else None,
            "technique": template.technique,
            "findings": template.findings,
            "impression": template.impression,
            "recommendation": template.recommendation,
            "active": template.active,
        }

    async def create_report_template(
        self, *, actor: Actor, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        name = str(data.get("name") or "").strip()
        if len(name) < 3:
            raise AppError(422, "radiology.template_name_required")
        exam_id = data.get("exam_id") or None
        modality = data.get("modality") or None
        if exam_id:
            exam = await self.repo.exam(str(exam_id))
            if exam is None:
                raise AppError(404, "radiology.exam_not_found")
            modality = modality or exam.modality
        if modality is not None and modality not in enums.IMAGING_MODALITIES:
            raise AppError(422, "imaging.modality_invalid", {"modality": modality})
        template = RadiologyReportTemplate(
            id=new_ulid(),
            name=name,
            modality=modality,
            exam_id=str(exam_id) if exam_id else None,
            technique=data.get("technique") or None,
            findings=data.get("findings") or None,
            impression=data.get("impression") or None,
            recommendation=data.get("recommendation") or None,
            active=bool(data.get("active", True)),
        )
        await self.repo.add_report_template(template)
        await self.audit.record(
            action="radiology.template_created",
            entity="radiology_report_template",
            entity_id=template.id,
            actor=actor,
            reason=template.name,
        )
        await self.session.commit()
        return await self._template_out(template)

    async def update_report_template(
        self, *, actor: Actor, template_id: str, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        template = await self.repo.report_template(template_id)
        if template is None:
            raise AppError(404, "radiology.template_not_found")
        if "exam_id" in data:
            exam_id = data["exam_id"] or None
            if exam_id:
                exam = await self.repo.exam(str(exam_id))
                if exam is None:
                    raise AppError(404, "radiology.exam_not_found")
            template.exam_id = str(exam_id) if exam_id else None
        if "modality" in data:
            modality = data["modality"] or None
            if modality is not None and modality not in enums.IMAGING_MODALITIES:
                raise AppError(422, "imaging.modality_invalid", {"modality": modality})
            template.modality = modality
        if data.get("name"):
            template.name = str(data["name"]).strip()
        for field in ("technique", "findings", "impression", "recommendation"):
            if field in data:
                setattr(template, field, data[field] or None)
        if data.get("active") is not None:
            template.active = bool(data["active"])
        await self.session.flush()
        await self.audit.record(
            action="radiology.template_updated",
            entity="radiology_report_template",
            entity_id=template.id,
            actor=actor,
        )
        await self.session.commit()
        return await self._template_out(template)

    async def delete_report_template(self, *, actor: Actor, template_id: str) -> None:
        template = await self.repo.report_template(template_id)
        if template is None:
            raise AppError(404, "radiology.template_not_found")
        await self.session.delete(template)
        await self.audit.record(
            action="radiology.template_deleted",
            entity="radiology_report_template",
            entity_id=template_id,
            actor=actor,
            reason=template.name,
        )
        await self.session.commit()

    # -- richieste --------------------------------------------------------
    async def create_request(
        self, *, actor: Actor, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        patient = await self.repo.patient(str(data.get("patient_id") or ""))
        if patient is None:
            raise AppError(404, "patient.not_found")
        exam = await self.repo.exam(str(data.get("exam_id") or ""))
        if exam is None:
            raise AppError(404, "radiology.exam_not_found")
        if not exam.active:
            raise AppError(409, "radiology.exam_inactive", {"code": exam.code})
        priority = str(data.get("priority") or "ROUTINE").upper()
        if priority not in RADIOLOGY_PRIORITIES:
            raise AppError(422, "radiology.priority_invalid", {"priority": priority})

        encounter_id = data.get("encounter_id") or None
        if encounter_id:
            encounter = await self.repo.encounter(str(encounter_id))
            if encounter is None:
                raise AppError(404, "lab.encounter_not_found")
            if encounter.patient_id != patient.id:
                raise AppError(409, "radiology.encounter_patient_mismatch")
        er_access_id = data.get("er_access_id") or None
        if er_access_id:
            access = await self.repo.er_access(str(er_access_id))
            if access is None:
                raise AppError(404, "er.access_not_found")
            if access.patient_id != patient.id:
                raise AppError(409, "radiology.er_patient_mismatch")
            if access.closed_at is not None:
                raise AppError(409, "radiology.er_access_closed")
            # Un esame chiesto in PS appartiene anche all'incontro del PS.
            encounter_id = encounter_id or access.encounter_id

        request = RadiologyRequest(
            id=new_ulid(),
            patient_id=patient.id,
            encounter_id=str(encounter_id) if encounter_id else None,
            er_access_id=str(er_access_id) if er_access_id else None,
            exam_id=exam.id,
            priority=priority,
            status="REQUESTED",
            clinical_question_enc=data.get("clinical_question") or None,
            requested_by=actor.user_id,
            requested_at=utcnow(),
            notes_enc=data.get("notes") or None,
        )
        await self.repo.add_request(request)
        await self.audit.record(
            action="radiology.request_created",
            entity="radiology_request",
            entity_id=request.id,
            patient_id=patient.id,
            actor=actor,
            reason=f"{exam.code} priorità {priority}",
        )
        await self.session.commit()
        row = await self.repo.request_row(request.id)
        return await self._request_out(row)

    async def list_requests(self, **filters: Any) -> list[dict[str, Any]]:
        rows = await self.repo.request_rows(**filters)
        return [await self._request_out(row) for row in rows]

    async def worklist(
        self, *, date: str | None = None, modality: str | None = None
    ) -> dict[str, Any]:
        rows = await self.repo.open_rows()
        if modality:
            rows = [row for row in rows if row[2].modality == modality]
        if date:
            day = _parse_day(date)
            rows = [
                row
                for row in rows
                if _same_day(row[0].requested_at, day)
                or (row[0].scheduled_at and _same_day(row[0].scheduled_at, day))
                or row[0].status in {"ARRIVED", "IN_PROGRESS"}
            ]
        counts_status: dict[str, int] = {}
        counts_priority: dict[str, int] = {}
        for row in rows:
            counts_status[row[0].status] = counts_status.get(row[0].status, 0) + 1
            counts_priority[row[0].priority] = counts_priority.get(row[0].priority, 0) + 1
        return {
            "date": date or utcnow().date().isoformat(),
            "generated_at": utcnow(),
            "rows": [await self._request_out(row) for row in rows],
            "counts_by_status": counts_status,
            "counts_by_priority": counts_priority,
        }

    async def request_detail(self, request_id: str) -> dict[str, Any]:
        row = await self.repo.request_row(request_id)
        if row is None:
            raise AppError(404, "radiology.request_not_found")
        request = row[0]
        study = row[5]
        report = row[6]
        patient = row[1]
        history_rows = await self.repo.patient_history(request.patient_id)
        report_out = await self._report_out(report)
        if report_out is not None:
            extras = await ReportMirror(self.session, self.settings).content(
                "radiology_report", report.id
            )
            report_out["appointments"] = extras.get("appointments", [])
            report_out["drugs"] = extras.get("drugs", [])
        return {
            "request": await self._request_out(row),
            "study": await self._study_out(study),
            "report": report_out,
            "patient": {
                "id": patient.id,
                "chart_number": patient.chart_number,
                "last_name": patient.last_name,
                "first_name": patient.first_name,
                "birth_date": patient.birth_date,
                "sex": patient.sex,
            },
            "history": [
                await self._request_out(item)
                for item in history_rows
                if item[0].id != request.id
            ][:10],
        }

    async def previous_reports(self, request_id: str) -> list[dict[str, Any]]:
        """Referti firmati precedenti dello stesso paziente, da cui copiare."""
        row = await self.repo.request_row(request_id)
        if row is None:
            raise AppError(404, "radiology.request_not_found")
        request = row[0]
        study = row[5]
        rows = await self.repo.previous_signed_reports(
            request.patient_id, exclude_study_id=study.id if study else None
        )
        out: list[dict[str, Any]] = []
        for item in rows:
            history_request, _patient, exam, _room, _user, history_study, report = item
            if history_study is None or report is None:
                continue
            radiologist = await self._user_name(report.radiologist_id)
            out.append(
                {
                    "report_id": report.id,
                    "study_id": history_study.id,
                    "request_id": history_request.id,
                    "exam_name": exam.name,
                    "modality": exam.modality,
                    "performed_at": history_study.performed_at,
                    "signed_at": report.signed_at,
                    "radiologist_name": radiologist,
                    "technique": report.technique_enc,
                    "findings": report.findings_enc,
                    "impression": report.impression_enc,
                    "recommendation": report.recommendation_enc,
                    "comparison": report.comparison_enc,
                }
            )
        return out

    async def schedule(
        self, *, actor: Actor, request_id: str, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        request = await self._request_or_404(request_id)
        if request.status not in {"REQUESTED", "SCHEDULED"}:
            self._ensure_transition(request, "SCHEDULED")
        scheduled_at = data.get("scheduled_at")
        if scheduled_at is None:
            raise AppError(422, "radiology.scheduled_at_required")
        request.scheduled_at = _as_utc(scheduled_at)
        room_id = data.get("room_id") or request.room_id
        if room_id:
            room = await self.repo.room(str(room_id))
            if room is None:
                raise AppError(404, "admin.room_not_found")
            request.room_id = room.id
        if data.get("notes"):
            request.notes_enc = str(data["notes"])
        request.status = "SCHEDULED"
        await self.session.flush()
        await self.audit.record(
            action="radiology.request_scheduled",
            entity="radiology_request",
            entity_id=request.id,
            patient_id=request.patient_id,
            actor=actor,
            reason=request.scheduled_at.isoformat(),
        )
        await self.session.commit()
        return await self._request_out(await self.repo.request_row(request.id))

    async def arrive(
        self, *, actor: Actor, request_id: str, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        request = await self._request_or_404(request_id)
        self._ensure_transition(request, "ARRIVED")
        request.status = "ARRIVED"
        if data.get("notes"):
            request.notes_enc = str(data["notes"])
        await self.session.flush()
        await self.audit.record(
            action="radiology.request_arrived",
            entity="radiology_request",
            entity_id=request.id,
            patient_id=request.patient_id,
            actor=actor,
        )
        await self.session.commit()
        return await self._request_out(await self.repo.request_row(request.id))

    async def start(
        self, *, actor: Actor, request_id: str, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        request = await self._request_or_404(request_id)
        if await self.repo.study_by_request(request.id) is not None:
            raise AppError(409, "radiology.study_already_started")
        self._ensure_transition(request, "IN_PROGRESS")
        room_id = data.get("room_id") or request.room_id
        if room_id:
            room = await self.repo.room(str(room_id))
            if room is None:
                raise AppError(404, "admin.room_not_found")
            room_id = room.id
        technologist_id = data.get("technologist_id") or actor.user_id
        if await self.repo.user(str(technologist_id)) is None:
            raise AppError(404, "admin.user_not_found")
        exam = await self.repo.exam(request.exam_id)
        if exam is None:
            raise AppError(404, "radiology.exam_not_found")
        study = RadiologyStudy(
            id=new_ulid(),
            request_id=request.id,
            accession_number=await self._accession(),
            modality=exam.modality,
            body_part=exam.body_part,
            performed_at=utcnow(),
            technologist_id=str(technologist_id),
            room_id=str(room_id) if room_id else None,
            equipment=data.get("equipment") or None,
            contrast_used=False,
            status="ACQUIRED",
        )
        await self.repo.add_study(study)
        request.status = "IN_PROGRESS"
        if room_id:
            request.room_id = str(room_id)
        await self.session.flush()
        await self.audit.record(
            action="radiology.study_started",
            entity="radiology_study",
            entity_id=study.id,
            patient_id=request.patient_id,
            actor=actor,
            reason=study.accession_number,
        )
        await self.session.commit()
        return await self._request_out(await self.repo.request_row(request.id))

    async def complete(
        self, *, actor: Actor, request_id: str, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        request = await self._request_or_404(request_id)
        study = await self.repo.study_by_request(request.id)
        if study is None:
            raise AppError(409, "radiology.study_not_started")
        self._ensure_transition(request, "COMPLETED")
        if data.get("images_count") is not None:
            study.images_count = int(data["images_count"])
        if data.get("dose_dlp") is not None:
            study.dose_dlp = data["dose_dlp"]
        study.contrast_used = bool(data.get("contrast_used", study.contrast_used))
        if data.get("contrast_agent"):
            study.contrast_agent = str(data["contrast_agent"])
        if data.get("notes"):
            study.notes_enc = str(data["notes"])
        request.status = "COMPLETED"
        await self.session.flush()
        await self.audit.record(
            action="radiology.study_completed",
            entity="radiology_study",
            entity_id=study.id,
            patient_id=request.patient_id,
            actor=actor,
            reason=f"{study.images_count or 0} immagini",
        )
        await self.session.commit()
        return await self._request_out(await self.repo.request_row(request.id))

    async def cancel(
        self, *, actor: Actor, request_id: str, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        request = await self._request_or_404(request_id)
        if request.status not in {"REQUESTED", "SCHEDULED", "ARRIVED"}:
            raise AppError(409, "radiology.cancel_not_allowed", {"status": request.status})
        reason = str(data.get("reason") or "").strip()
        if len(reason) < 5:
            raise AppError(422, "radiology.cancel_reason_required")
        request.status = "CANCELLED"
        request.cancelled_reason_enc = reason
        await self.session.flush()
        await self.audit.record(
            action="radiology.request_cancelled",
            entity="radiology_request",
            entity_id=request.id,
            patient_id=request.patient_id,
            actor=actor,
            reason=reason,
        )
        await self.session.commit()
        return await self._request_out(await self.repo.request_row(request.id))

    async def claim(self, *, actor: Actor, study_id: str) -> dict[str, Any]:
        """Presa in carico dell'esame da parte del radiologo."""
        study = await self.repo.study(study_id)
        if study is None:
            raise AppError(404, "radiology.study_not_found")
        if study.status == "REPORTED":
            raise AppError(409, "radiology.report_signed")
        if (
            study.assigned_radiologist_id
            and study.assigned_radiologist_id != actor.user_id
        ):
            name = await self._user_name(study.assigned_radiologist_id)
            raise AppError(
                409, "radiology.study_claimed", {"radiologist": name or "altro radiologo"}
            )
        study.assigned_radiologist_id = actor.user_id
        request = await self._request_or_404(study.request_id)
        await self.session.flush()
        await self.audit.record(
            action="radiology.study_claimed",
            entity="radiology_study",
            entity_id=study.id,
            patient_id=request.patient_id,
            actor=actor,
        )
        await self.session.commit()
        return await self._request_out(await self.repo.request_row(request.id))

    async def release(self, *, actor: Actor, study_id: str) -> dict[str, Any]:
        """Rilascia la presa in carico (solo chi l'ha aperta o un amministratore)."""
        study = await self.repo.study(study_id)
        if study is None:
            raise AppError(404, "radiology.study_not_found")
        if (
            study.assigned_radiologist_id
            and study.assigned_radiologist_id != actor.user_id
            and actor.role != "admin"
        ):
            raise AppError(409, "radiology.study_claimed_by_other")
        study.assigned_radiologist_id = None
        request = await self._request_or_404(study.request_id)
        await self.session.flush()
        await self.audit.record(
            action="radiology.study_released",
            entity="radiology_study",
            entity_id=study.id,
            patient_id=request.patient_id,
            actor=actor,
        )
        await self.session.commit()
        return await self._request_out(await self.repo.request_row(request.id))

    # -- refertazione -----------------------------------------------------
    async def awaiting_report(self) -> list[dict[str, Any]]:
        rows = await self.repo.reports_awaiting_signature()
        return [await self._request_out(row) for row in rows]

    async def save_report(
        self, *, actor: Actor, study_id: str, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        study = await self.repo.study(study_id)
        if study is None:
            raise AppError(404, "radiology.study_not_found")
        request = await self._request_or_404(study.request_id)
        if request.status == "IN_PROGRESS":
            raise AppError(409, "radiology.study_not_completed")
        report = await self.repo.report_by_study(study.id)
        if report is not None and report.status == "FINAL":
            raise AppError(409, "radiology.report_signed")
        if (
            study.assigned_radiologist_id
            and study.assigned_radiologist_id != actor.user_id
        ):
            name = await self._user_name(study.assigned_radiologist_id)
            raise AppError(
                409, "radiology.study_claimed", {"radiologist": name or "altro radiologo"}
            )
        study.assigned_radiologist_id = actor.user_id
        if report is None:
            report = RadiologyReport(
                id=new_ulid(),
                study_id=study.id,
                radiologist_id=actor.user_id,
                status="DRAFT",
                critical_finding=False,
            )
            await self.repo.add_report(report)
        else:
            report.radiologist_id = actor.user_id
        report.technique_enc = data.get("technique") or None
        report.findings_enc = str(data["findings"])
        report.impression_enc = str(data["impression"])
        report.recommendation_enc = data.get("recommendation") or None
        report.comparison_enc = data.get("comparison") or None
        report.critical_finding = bool(data.get("critical_finding", False))
        await self.session.flush()
        await ReportMirror(self.session, self.settings).upsert(
            actor=actor,
            patient_id=request.patient_id,
            encounter_id=request.encounter_id,
            kind="RADIOLOGY",
            source_type="radiology_report",
            source_id=report.id,
            plain_text=_report_plain_text(
                report.technique_enc,
                report.findings_enc,
                report.impression_enc,
                report.recommendation_enc,
                report.comparison_enc,
            ),
            diagnosis=report.impression_enc,
            content={
                "appointments": normalize_appointments(data.get("appointments")),
                "drugs": normalize_drugs(data.get("drugs")),
            },
        )
        await self.audit.record(
            action="radiology.report_drafted",
            entity="radiology_report",
            entity_id=report.id,
            patient_id=request.patient_id,
            actor=actor,
        )
        await self.session.commit()
        return await self._report_out(report) or {}

    async def sign_report(self, *, actor: Actor, study_id: str) -> dict[str, Any]:
        study = await self.repo.study(study_id)
        if study is None:
            raise AppError(404, "radiology.study_not_found")
        report = await self.repo.report_by_study(study.id)
        if report is None:
            raise AppError(409, "radiology.report_missing")
        if report.status == "FINAL":
            raise AppError(409, "radiology.report_signed")
        if not report.findings_enc or not report.impression_enc:
            raise AppError(409, "radiology.report_incomplete")
        request = await self._request_or_404(study.request_id)
        report.status = "FINAL"
        report.signed_at = utcnow()
        study.status = "REPORTED"
        request.status = "REPORTED"
        await self.session.flush()
        await ReportMirror(self.session, self.settings).upsert(
            actor=actor,
            patient_id=request.patient_id,
            encounter_id=request.encounter_id,
            kind="RADIOLOGY",
            source_type="radiology_report",
            source_id=report.id,
            plain_text=_report_plain_text(
                report.technique_enc,
                report.findings_enc,
                report.impression_enc,
                report.recommendation_enc,
                report.comparison_enc,
            ),
            diagnosis=report.impression_enc,
            content=None,
            signed=True,
            signer_id=actor.user_id,
            signer_role=actor.role,
        )
        await self.audit.record(
            action="radiology.report_signed",
            entity="radiology_report",
            entity_id=report.id,
            patient_id=request.patient_id,
            actor=actor,
            reason=study.accession_number,
        )
        await self.session.commit()
        return await self._report_out(await self.repo.report_by_study(study.id)) or {}

    async def add_addendum(
        self, *, actor: Actor, study_id: str, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        study = await self.repo.study(study_id)
        if study is None:
            raise AppError(404, "radiology.study_not_found")
        report = await self.repo.report_by_study(study.id)
        if report is None or report.status != "FINAL":
            raise AppError(409, "radiology.report_not_signed")
        text = str(data.get("addendum") or "").strip()
        if len(text) < 3:
            raise AppError(422, "radiology.addendum_required")
        previous = report.addendum_enc or ""
        stamp = utcnow().strftime("%d/%m/%Y %H:%M")
        report.addendum_enc = f"{previous}\n[{stamp}] {text}".strip()
        request = await self._request_or_404(study.request_id)
        await self.session.flush()
        await ReportMirror(self.session, self.settings).upsert(
            actor=actor,
            patient_id=request.patient_id,
            encounter_id=request.encounter_id,
            kind="RADIOLOGY",
            source_type="radiology_report",
            source_id=report.id,
            plain_text=_report_plain_text(
                report.technique_enc,
                report.findings_enc,
                report.impression_enc,
                report.recommendation_enc,
                report.comparison_enc,
            ),
            diagnosis=report.impression_enc,
            content=None,
            addendum=f"[{stamp}] {text}",
        )
        await self.audit.record(
            action="radiology.report_addendum",
            entity="radiology_report",
            entity_id=report.id,
            patient_id=request.patient_id,
            actor=actor,
        )
        await self.session.commit()
        return await self._report_out(await self.repo.report_by_study(study.id)) or {}

    async def notify_critical(
        self, *, actor: Actor, study_id: str, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        study = await self.repo.study(study_id)
        if study is None:
            raise AppError(404, "radiology.study_not_found")
        report = await self.repo.report_by_study(study.id)
        if report is None or not report.critical_finding:
            raise AppError(409, "radiology.no_critical_finding")
        notified_to = str(data.get("notified_to") or "").strip()
        if len(notified_to) < 2:
            raise AppError(422, "radiology.notified_to_required")
        report.critical_notified_at = utcnow()
        report.critical_notified_to_enc = notified_to
        request = await self._request_or_404(study.request_id)
        await self.session.flush()
        await self.audit.record(
            action="radiology.critical_notified",
            entity="radiology_report",
            entity_id=report.id,
            patient_id=request.patient_id,
            actor=actor,
            reason=f"comunicato a {notified_to}; nota: {data.get('note') or '—'}",
        )
        await self.session.commit()
        return await self._report_out(report) or {}

    # -- statistiche ------------------------------------------------------
    async def stats(
        self, *, date_from: datetime | None = None, date_to: datetime | None = None
    ) -> dict[str, Any]:
        now = utcnow()
        end = _as_utc(date_to) if date_to else now
        start = _as_utc(date_from) if date_from else end - timedelta(days=30)
        requested = await self.repo.count_requests(date_from=start, date_to=end)
        cancelled = await self.repo.count_requests(
            statuses=["CANCELLED"], date_from=start, date_to=end
        )
        open_requests = await self.repo.count_requests(statuses=list(OPEN_STATUSES))
        awaiting = await self.repo.reports_awaiting_signature(limit=500)
        critical_pending = await self.repo.count_critical_pending()
        signed = await self.repo.signed_reports(date_from=start, date_to=end)
        turnarounds = [
            value
            for value in (
                _minutes_between(requested_at, signed_at)
                for requested_at, signed_at in signed
            )
            if value is not None
        ]
        completed = await self.repo.count_studies_performed(
            date_from=start, date_to=end
        )
        return {
            "from": start,
            "to": end,
            "requested": requested,
            "completed": completed,
            "reported": len(signed),
            "cancelled": cancelled,
            "open_requests": open_requests,
            "awaiting_report": len(awaiting),
            "critical_pending": critical_pending,
            "average_turnaround_minutes": (
                round(sum(turnarounds) / len(turnarounds), 1) if turnarounds else None
            ),
            "by_modality": [
                {"modality": modality, "count": count}
                for modality, count in await self.repo.counts_by_modality(
                    date_from=start, date_to=end
                )
            ],
            "by_priority": [
                {"priority": priority, "label": _priority_label(priority), "count": count}
                for priority, count in await self.repo.counts_by_priority(
                    date_from=start, date_to=end
                )
            ],
        }

    # -- Orthanc (server DICOM) -------------------------------------------
    async def list_orthanc_studies(self, *, limit: int = 200) -> list[dict[str, Any]]:
        studies = await OrthancClient(self.settings).list_studies(limit=limit)
        linked_rows = await self.repo.studies_by_orthanc_ids(
            [item["orthanc_id"] for item in studies]
        )
        linked = {row.orthanc_study_id: row for row in linked_rows}
        out: list[dict[str, Any]] = []
        for item in studies:
            study = linked.get(item["orthanc_id"])
            out.append(
                {
                    **item,
                    "request_id": study.request_id if study else None,
                    "open_care_study_id": study.id if study else None,
                }
            )
        out.sort(
            key=lambda entry: (
                entry.get("study_date") or "",
                entry.get("study_time") or "",
            ),
            reverse=True,
        )
        return out

    async def orthanc_preview(self, orthanc_id: str) -> bytes:
        return await OrthancClient(self.settings).preview(orthanc_id)

    async def import_orthanc_study(
        self, *, actor: Actor, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        orthanc_id = str(data.get("orthanc_study_id") or "").strip()
        if not orthanc_id:
            raise AppError(422, "radiology.orthanc_study_required")
        patient = await self.repo.patient(str(data.get("patient_id") or ""))
        if patient is None:
            raise AppError(404, "patient.not_found")
        exam = await self.repo.exam(str(data.get("exam_id") or ""))
        if exam is None:
            raise AppError(404, "radiology.exam_not_found")
        if await self.repo.study_by_orthanc_id(orthanc_id) is not None:
            raise AppError(409, "radiology.orthanc_already_imported")
        remote = await OrthancClient(self.settings).study(orthanc_id)

        accession = str(remote.get("accession_number") or "").strip()
        if (
            not accession
            or len(accession) > 48
            or await self.repo.accession_exists(accession)
        ):
            accession = await self._accession()
        modality = next(
            (
                item
                for item in remote.get("modalities", [])
                if item in enums.IMAGING_MODALITIES
            ),
            exam.modality,
        )
        performed_at = _orthanc_datetime(
            remote.get("study_date"), remote.get("study_time")
        ) or utcnow()
        request = RadiologyRequest(
            id=new_ulid(),
            patient_id=patient.id,
            exam_id=exam.id,
            priority="ROUTINE",
            status="COMPLETED",
            requested_by=actor.user_id,
            requested_at=performed_at,
        )
        await self.repo.add_request(request)
        study = RadiologyStudy(
            id=new_ulid(),
            request_id=request.id,
            accession_number=accession,
            modality=modality,
            body_part=exam.body_part,
            performed_at=performed_at,
            technologist_id=actor.user_id,
            equipment=remote.get("description") or None,
            contrast_used=False,
            images_count=remote.get("instances_count") or None,
            status="ACQUIRED",
            orthanc_study_id=orthanc_id,
        )
        await self.repo.add_study(study)
        await self.audit.record(
            action="radiology.orthanc_imported",
            entity="radiology_study",
            entity_id=study.id,
            patient_id=patient.id,
            actor=actor,
            reason=orthanc_id,
        )
        await self.session.commit()
        row = await self.repo.request_row(request.id)
        return await self._request_out(row)

    # -- helper -----------------------------------------------------------
    async def _request_or_404(self, request_id: str) -> RadiologyRequest:
        request = await self.repo.request(request_id)
        if request is None:
            raise AppError(404, "radiology.request_not_found")
        return request

    @staticmethod
    def _ensure_transition(request: RadiologyRequest, target: str) -> None:
        if request.status not in RADIOLOGY_REQUEST_STATUSES:
            raise AppError(409, "radiology.status_invalid", {"status": request.status})
        if target in _TRANSITIONS.get(request.status, set()):
            return
        raise AppError(
            409,
            "radiology.transition_not_allowed",
            {"status": request.status, "target": target},
        )

    async def _accession(self) -> str:
        for _attempt in range(5):
            # I primi caratteri dell'ULID sono il timestamp: due esami aperti
            # nello stesso millisecondo avrebbero lo stesso prefisso. La parte
            # finale e' casuale ed evita la collisione dell'accession.
            candidate = f"ACC-{utcnow():%Y%m%d}-{new_ulid()[-6:]}"
            if not await self.repo.accession_exists(candidate):
                return candidate
        raise AppError(500, "radiology.accession_conflict")

    async def _user_name(self, user_id: str | None) -> str | None:
        if not user_id:
            return None
        if user_id not in self._user_names:
            user = await self.repo.user(user_id)
            self._user_names[user_id] = user.full_name if user else None
        return self._user_names[user_id]

    async def _request_out(self, row: RequestRow) -> dict[str, Any]:
        (
            request,
            patient,
            exam,
            room,
            requested_by,
            study,
            report,
        ) = row
        origin = (
            "ER"
            if request.er_access_id
            else ("WARD" if request.encounter_id else "OUTPATIENT")
        )
        waiting = (
            _minutes_between(request.requested_at, utcnow())
            if request.status in OPEN_STATUSES
            else None
        )
        assigned_id = study.assigned_radiologist_id if study else None
        return {
            "id": request.id,
            "patient_id": request.patient_id,
            "patient_name": f"{patient.last_name} {patient.first_name}".strip(),
            "chart_number": patient.chart_number,
            "encounter_id": request.encounter_id,
            "er_access_id": request.er_access_id,
            "exam_id": exam.id,
            "exam_code": exam.code,
            "exam_name": exam.name,
            "modality": exam.modality,
            "body_part": exam.body_part,
            "priority": request.priority,
            "status": request.status,
            "clinical_question": request.clinical_question_enc,
            "requested_at": request.requested_at,
            "scheduled_at": request.scheduled_at,
            "room_id": request.room_id,
            "room_name": room.name if room else None,
            "requested_by_name": requested_by.full_name if requested_by else None,
            "origin": origin,
            "origin_label": _ORIGIN_LABELS[origin],
            "study_id": study.id if study else None,
            "accession_number": study.accession_number if study else None,
            "performed_at": study.performed_at if study else None,
            "report_status": report.status if report else None,
            "report_id": report.id if report else None,
            "critical_finding": bool(report.critical_finding) if report else False,
            "critical_notified_at": report.critical_notified_at if report else None,
            "cancelled_reason": request.cancelled_reason_enc,
            "waiting_minutes": waiting,
            "notes": request.notes_enc,
            "assigned_radiologist_id": assigned_id,
            "assigned_radiologist_name": (
                await self._user_name(assigned_id) if assigned_id else None
            ),
        }

    async def _study_out(self, study: RadiologyStudy | None) -> dict[str, Any] | None:
        if study is None:
            return None
        technologist = (
            await self.repo.user(study.technologist_id) if study.technologist_id else None
        )
        room = await self.repo.room(study.room_id) if study.room_id else None
        return {
            "id": study.id,
            "request_id": study.request_id,
            "accession_number": study.accession_number,
            "modality": study.modality,
            "body_part": study.body_part,
            "performed_at": study.performed_at,
            "technologist_id": study.technologist_id,
            "technologist_name": technologist.full_name if technologist else None,
            "room_id": study.room_id,
            "room_name": room.name if room else None,
            "equipment": study.equipment,
            "contrast_used": study.contrast_used,
            "contrast_agent": study.contrast_agent,
            "images_count": study.images_count,
            "dose_dlp": float(study.dose_dlp) if study.dose_dlp is not None else None,
            "status": study.status,
            "notes": study.notes_enc,
            "orthanc_study_id": study.orthanc_study_id,
            "assigned_radiologist_id": study.assigned_radiologist_id,
            "assigned_radiologist_name": (
                await self._user_name(study.assigned_radiologist_id)
                if study.assigned_radiologist_id
                else None
            ),
        }

    async def _report_out(self, report: RadiologyReport | None) -> dict[str, Any] | None:
        if report is None:
            return None
        radiologist = await self.repo.user(report.radiologist_id)
        return {
            "id": report.id,
            "study_id": report.study_id,
            "radiologist_id": report.radiologist_id,
            "radiologist_name": radiologist.full_name if radiologist else None,
            "technique": report.technique_enc,
            "findings": report.findings_enc,
            "impression": report.impression_enc,
            "recommendation": report.recommendation_enc,
            "comparison": report.comparison_enc,
            "critical_finding": report.critical_finding,
            "critical_notified_at": report.critical_notified_at,
            "critical_notified_to": report.critical_notified_to_enc,
            "addendum": report.addendum_enc,
            "status": report.status,
            "signed_at": report.signed_at,
        }


def _orthanc_datetime(study_date: str | None, study_time: str | None) -> datetime | None:
    if not study_date:
        return None
    try:
        return datetime.fromisoformat(f"{study_date}T{study_time or '00:00:00'}")
    except ValueError:
        return None


def _report_plain_text(
    technique: str | None,
    findings: str | None,
    impression: str | None,
    recommendation: str | None,
    comparison: str | None,
) -> str:
    parts: list[str] = []
    if technique:
        parts.append(f"Tecnica: {technique}")
    if findings:
        parts.append(f"Reperti: {findings}")
    if impression:
        parts.append(f"Conclusione: {impression}")
    if recommendation:
        parts.append(f"Consigli: {recommendation}")
    if comparison:
        parts.append(f"Confronto: {comparison}")
    return "\n\n".join(parts)


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is not None:
        return naive_utc(value.astimezone(UTC))
    return value


def _parse_day(value: str) -> datetime:
    try:
        return datetime.fromisoformat(value).replace(tzinfo=None)
    except ValueError:
        raise AppError(422, "radiology.date_invalid", {"date": value}) from None


def _same_day(value: datetime, day: datetime) -> bool:
    return value.date() == day.date()
