# SPDX-License-Identifier: AGPL-3.0-or-later
"""Casi d'uso del laboratorio e della diagnostica per immagini.

Il flag è calcolato al momento dell'inserimento con l'intervallo più specifico
(sesso e fascia d'età) e fotografato nel risultato. La validazione è consentita
solo quando tutte le voci hanno un risultato.
"""

from __future__ import annotations

import base64
import binascii
import json
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from opencare.core.artifacts import ArtifactStore
from opencare.core.config import Settings
from opencare.core.errors import AppError
from opencare.core.ids import new_ulid
from opencare.core.timeutil import naive_utc, utcnow
from opencare.db.models import (
    ImagingAttachment,
    ImagingStudy,
    LabReferenceRange,
    LabResult,
    LabTest,
    ServiceRequest,
    ServiceRequestItem,
)
from opencare.domain import enums
from opencare.domain.actor import Actor
from opencare.domain.lab import (
    age_on,
    compute_flag,
    range_snapshot,
    select_range,
    to_decimal,
)
from opencare.repositories.lab import LabRepository
from opencare.services.audit import AuditService

_REQUEST_TRANSITIONS = {
    "REQUESTED": {"ACCEPTED", "CANCELLED"},
    "ACCEPTED": {"COLLECTED", "CANCELLED"},
    "COLLECTED": {"IN_PROGRESS", "RESULTED", "CANCELLED"},
    "IN_PROGRESS": {"RESULTED", "CANCELLED"},
    "RESULTED": {"VALIDATED"},
    "VALIDATED": {"DELIVERED"},
    "DELIVERED": set(),
    "CANCELLED": set(),
}

_MAX_ATTACHMENT_BYTES = 8 * 1024 * 1024


def _media_type(data: bytes) -> str | None:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"%PDF-"):
        return "application/pdf"
    return None


class LabService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self.session = session
        self.settings = settings
        self.repo = LabRepository(session)
        self.audit = AuditService(session)
        self.store = ArtifactStore(settings.artifact_dir)

    # -- catalogo ---------------------------------------------------------
    async def list_tests(self) -> list[LabTest]:
        return await self.repo.tests()

    async def create_test(self, *, actor: Actor, data: Mapping[str, Any]) -> LabTest:
        code = str(data.get("code") or "").strip().upper()
        if not code:
            raise AppError(422, "lab.test_code_required")
        if await self.repo.test_by_code(code) is not None:
            raise AppError(409, "lab.test_exists", {"code": code})
        result_type = str(data.get("result_type") or "NUMERIC").upper()
        if result_type not in enums.LAB_RESULT_TYPES:
            raise AppError(422, "lab.result_type_invalid", {"result_type": result_type})
        test = LabTest(
            id=new_ulid(),
            code=code,
            name_key=str(data.get("name_key") or f"lab.test.{code.lower()}"),
            specimen=data.get("specimen"),
            unit=data.get("unit"),
            result_type=result_type,
            active=bool(data.get("active", True)),
        )
        await self.repo.add_test(test)
        await self.audit.record(
            action="lab.test_created",
            entity="lab_test",
            entity_id=test.id,
            actor=actor,
            reason=code,
        )
        await self.session.commit()
        return test

    async def update_test(
        self, *, actor: Actor, test_id: str, data: Mapping[str, Any]
    ) -> LabTest:
        test = await self.repo.test(test_id)
        if test is None:
            raise AppError(404, "lab.test_not_found")
        if data.get("name_key"):
            test.name_key = str(data["name_key"])
        if data.get("specimen"):
            test.specimen = str(data["specimen"])
        if data.get("unit"):
            test.unit = str(data["unit"])
        if data.get("result_type"):
            result_type = str(data["result_type"]).upper()
            if result_type not in enums.LAB_RESULT_TYPES:
                raise AppError(422, "lab.result_type_invalid", {"result_type": result_type})
            test.result_type = result_type
        if data.get("active") is not None:
            test.active = bool(data["active"])
        await self.session.flush()
        await self.audit.record(
            action="lab.test_updated",
            entity="lab_test",
            entity_id=test.id,
            actor=actor,
            reason="catalogo",
        )
        await self.session.commit()
        return test

    async def ranges(self, test_id: str) -> list[LabReferenceRange]:
        return await self.repo.ranges(test_id)

    async def add_range(
        self, *, actor: Actor, test_id: str, data: Mapping[str, Any]
    ) -> LabReferenceRange:
        test = await self.repo.test(test_id)
        if test is None:
            raise AppError(404, "lab.test_not_found")
        sex = data.get("sex")
        if sex and str(sex).upper() not in enums.SEX_VALUES:
            raise AppError(422, "lab.sex_invalid", {"sex": sex})
        low = to_decimal(data.get("low"))
        high = to_decimal(data.get("high"))
        if low is not None and high is not None and low > high:
            raise AppError(422, "lab.range_invalid")
        item = LabReferenceRange(
            id=new_ulid(),
            lab_test_id=test.id,
            sex=str(sex).upper() if sex else None,
            age_min=data.get("age_min"),
            age_max=data.get("age_max"),
            low=low,
            high=high,
            critical_low=to_decimal(data.get("critical_low")),
            critical_high=to_decimal(data.get("critical_high")),
            unit=data.get("unit") or test.unit,
        )
        await self.repo.add_range(item)
        await self.audit.record(
            action="lab.range_created",
            entity="lab_reference_range",
            entity_id=item.id,
            actor=actor,
            reason=test.code,
        )
        await self.session.commit()
        return item

    # -- richieste --------------------------------------------------------
    async def create_request(
        self, *, actor: Actor, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        kind = str(data.get("kind") or "LAB").upper()
        if kind not in enums.SERVICE_REQUEST_KINDS:
            raise AppError(422, "lab.request_kind_invalid", {"kind": kind})
        priority = str(data.get("priority") or "ROUTINE").upper()
        if priority not in enums.SERVICE_REQUEST_PRIORITIES:
            raise AppError(422, "lab.priority_invalid", {"priority": priority})
        encounter = None
        if data.get("encounter_id"):
            encounter = await self.repo.encounter(str(data["encounter_id"]))
        elif data.get("er_access_id"):
            access = await self.repo.er_access(str(data["er_access_id"]))
            if access is not None:
                encounter = await self.repo.encounter(access.encounter_id)
        if encounter is None:
            raise AppError(422, "lab.encounter_required")
        test_ids = data.get("lab_test_ids") or []
        if kind == "LAB" and not test_ids:
            raise AppError(422, "lab.test_required")
        tests: list[LabTest] = []
        for test_id in test_ids:
            test = await self.repo.test(str(test_id))
            if test is None or not test.active:
                raise AppError(404, "lab.test_not_found", {"test_id": test_id})
            tests.append(test)
        request = ServiceRequest(
            id=new_ulid(),
            encounter_id=encounter.id,
            kind=kind,
            priority=priority,
            status="REQUESTED",
            requested_by=actor.user_id or "",
            requested_at=utcnow(),
            clinical_question_enc=data.get("clinical_question"),
            er_access_id=str(data["er_access_id"]) if data.get("er_access_id") else None,
            triage_priority=data.get("triage_priority"),
        )
        await self.repo.add_request(request)
        await self.repo.add_items(
            [
                ServiceRequestItem(
                    id=new_ulid(),
                    request_id=request.id,
                    lab_test_id=test.id,
                    status="REQUESTED",
                )
                for test in tests
            ]
        )
        await self.audit.record(
            action="lab.request_created",
            entity="service_request",
            entity_id=request.id,
            patient_id=encounter.patient_id,
            actor=actor,
            reason=f"{kind} {priority} tests={len(tests)}",
        )
        await self.session.commit()
        return await self.request_detail(request.id)

    async def worklist(
        self, *, kind: str | None, status: str | None, limit: int
    ) -> list[dict]:
        return await self.repo.worklist(
            kind=kind.upper() if kind else None,
            status=status.upper() if status else None,
            limit=limit,
        )

    async def request_detail(self, request_id: str) -> dict[str, Any]:
        request = await self.repo.request(request_id)
        if request is None:
            raise AppError(404, "lab.request_not_found")
        encounter = await self.repo.encounter(request.encounter_id or "")
        patient = (
            await self.repo.patient(encounter.patient_id) if encounter else None
        )
        rows = await self.repo.request_detail_rows(request.id)
        return {
            "request": {
                "id": request.id,
                "encounter_id": request.encounter_id,
                "kind": request.kind,
                "priority": request.priority,
                "status": request.status,
                "requested_at": request.requested_at,
                "requested_by": request.requested_by,
                "clinical_question": request.clinical_question_enc,
                "er_access_id": request.er_access_id,
                "triage_priority": request.triage_priority,
            },
            "patient": {
                "patient_id": patient.id if patient else None,
                "chart_number": patient.chart_number if patient else None,
                "last_name": patient.last_name if patient else None,
                "first_name": patient.first_name if patient else None,
            },
            "items": [
                {
                    "item_id": row["item_id"],
                    "status": row["item_status"],
                    "specimen_barcode": row["specimen_barcode"],
                    "collected_at": row["collected_at"],
                    "test_id": row["test_id"],
                    "test_code": row["test_code"],
                    "name_key": row["name_key"],
                    "unit": row["unit"],
                    "result_type": row["result_type"],
                    "result": {
                        "id": row["result_id"],
                        "value_numeric": float(row["value_numeric"])
                        if row["value_numeric"] is not None
                        else None,
                        "value_text": row["value_text_enc"],
                        "flag": row["flag"],
                        "reference_snapshot": json.loads(row["reference_snapshot"])
                        if row["reference_snapshot"]
                        else None,
                        "resulted_at": row["resulted_at"],
                        "validated_at": row["validated_at"],
                    }
                    if row["result_id"]
                    else None,
                }
                for row in rows
            ],
        }

    async def _transition(
        self, request: ServiceRequest, target: str
    ) -> None:
        if target not in _REQUEST_TRANSITIONS.get(request.status, set()):
            raise AppError(
                409,
                "lab.request_transition_invalid",
                {"from": request.status, "to": target},
            )

    async def accept(self, *, actor: Actor, request_id: str) -> dict[str, Any]:
        request = await self.repo.request(request_id)
        if request is None:
            raise AppError(404, "lab.request_not_found")
        await self._transition(request, "ACCEPTED")
        request.status = "ACCEPTED"
        for item in await self.repo.items(request.id):
            item.status = "ACCEPTED"
        await self.session.flush()
        await self.audit.record(
            action="lab.request_accepted",
            entity="service_request",
            entity_id=request.id,
            actor=actor,
        )
        await self.session.commit()
        return await self.request_detail(request.id)

    async def collect(
        self, *, actor: Actor, request_id: str, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        request = await self.repo.request(request_id)
        if request is None:
            raise AppError(404, "lab.request_not_found")
        await self._transition(request, "COLLECTED")
        now = utcnow()
        barcode = data.get("barcode")
        for item in await self.repo.items(request.id):
            item.status = "COLLECTED"
            item.collected_at = now
            item.collected_by = actor.user_id
            item.specimen_barcode = (
                str(barcode)
                if barcode
                else f"LAB-{item.id[-10:].upper()}"
            )
        request.status = "COLLECTED"
        await self.session.flush()
        await self.audit.record(
            action="lab.request_collected",
            entity="service_request",
            entity_id=request.id,
            actor=actor,
            reason=data.get("notes") or None,
        )
        await self.session.commit()
        return await self.request_detail(request.id)

    async def enter_results(
        self, *, actor: Actor, request_id: str, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        request = await self.repo.request(request_id)
        if request is None:
            raise AppError(404, "lab.request_not_found")
        if request.status not in ("COLLECTED", "IN_PROGRESS"):
            raise AppError(
                409, "lab.request_not_collected", {"status": request.status}
            )
        entries = data.get("results")
        if not isinstance(entries, list) or not entries:
            raise AppError(422, "lab.results_required")
        encounter = await self.repo.encounter(request.encounter_id or "")
        patient = await self.repo.patient(encounter.patient_id) if encounter else None
        sex = patient.sex if patient else None
        age = age_on(patient.birth_date if patient else None, utcnow().date())
        entered = 0
        for entry in entries:
            if not isinstance(entry, Mapping):
                continue
            item = await self.repo.item(str(entry.get("item_id") or ""))
            if item is None or item.request_id != request.id:
                raise AppError(404, "lab.request_item_not_found", {"item_id": entry.get("item_id")})
            if await self.repo.result_for_item(item.id) is not None:
                raise AppError(409, "lab.result_already_entered", {"item_id": item.id})
            test = await self.repo.test(item.lab_test_id)
            if test is None:
                raise AppError(500, "lab.test_missing")
            numeric = to_decimal(entry.get("value_numeric"))
            text_value = entry.get("value_text")
            if test.result_type == "NUMERIC" and numeric is None:
                raise AppError(
                    422, "lab.numeric_value_required", {"test_code": test.code}
                )
            if test.result_type != "NUMERIC" and not text_value:
                raise AppError(422, "lab.text_value_required", {"test_code": test.code})
            reference = select_range(
                await self.repo.ranges(test.id), sex=sex, age=age
            )
            flag = compute_flag(
                numeric,
                low=getattr(reference, "low", None),
                high=getattr(reference, "high", None),
                critical_low=getattr(reference, "critical_low", None),
                critical_high=getattr(reference, "critical_high", None),
            )
            await self.repo.add_result(
                LabResult(
                    id=new_ulid(),
                    request_item_id=item.id,
                    value_numeric=numeric,
                    value_text_enc=str(text_value) if text_value else None,
                    unit=test.unit or getattr(reference, "unit", None),
                    flag=flag,
                    reference_snapshot=json.dumps(
                        range_snapshot(reference, sex=sex, age=age),
                        ensure_ascii=False,
                        sort_keys=True,
                    ),
                    resulted_at=utcnow(),
                    entered_by=actor.user_id or "",
                )
            )
            item.status = "RESULTED"
            entered += 1
        if entered == 0:
            raise AppError(422, "lab.results_required")
        all_items = await self.repo.items(request.id)
        request.status = (
            "RESULTED"
            if all(item.status == "RESULTED" for item in all_items)
            else "IN_PROGRESS"
        )
        await self.session.flush()
        await self.audit.record(
            action="lab.results_entered",
            entity="service_request",
            entity_id=request.id,
            actor=actor,
            reason=f"voci={entered}",
        )
        await self.session.commit()
        return await self.request_detail(request.id)

    async def validate(self, *, actor: Actor, request_id: str) -> dict[str, Any]:
        request = await self.repo.request(request_id)
        if request is None:
            raise AppError(404, "lab.request_not_found")
        results = await self.repo.results_for_request(request.id)
        missing = len(await self.repo.items(request.id)) - len(results)
        if request.status in ("COLLECTED", "IN_PROGRESS") or missing > 0:
            raise AppError(409, "lab.results_incomplete", {"missing": missing})
        await self._transition(request, "VALIDATED")
        now = utcnow()
        for result in results:
            if result.validated_at is None:
                result.validated_by = actor.user_id
                result.validated_at = now
        for item in await self.repo.items(request.id):
            item.status = "VALIDATED"
        request.status = "VALIDATED"
        await self.session.flush()
        await self.audit.record(
            action="lab.results_validated",
            entity="service_request",
            entity_id=request.id,
            actor=actor,
            reason=f"voci={len(results)}",
        )
        await self.session.commit()
        return await self.request_detail(request.id)

    async def cancel(
        self, *, actor: Actor, request_id: str, reason: str | None
    ) -> dict[str, Any]:
        request = await self.repo.request(request_id)
        if request is None:
            raise AppError(404, "lab.request_not_found")
        cleaned = (reason or "").strip()
        if len(cleaned) < 10:
            raise AppError(422, "lab.cancel_reason_required", {"min_length": 10})
        await self._transition(request, "CANCELLED")
        request.status = "CANCELLED"
        request.cancellation_reason_enc = cleaned
        for item in await self.repo.items(request.id):
            item.status = "CANCELLED"
        await self.session.flush()
        await self.audit.record(
            action="lab.request_cancelled",
            entity="service_request",
            entity_id=request.id,
            actor=actor,
            reason=cleaned[:300],
        )
        await self.session.commit()
        return await self.request_detail(request.id)

    async def series(
        self, *, patient_id: str, test_code: str, limit: int
    ) -> list[dict]:
        rows = await self.repo.series(
            patient_id=patient_id, test_code=test_code.upper(), limit=limit
        )
        return [
            {
                "resulted_at": row["resulted_at"],
                "value_numeric": float(row["value_numeric"])
                if row["value_numeric"] is not None
                else None,
                "value_text": row["value_text_enc"],
                "unit": row["unit"],
                "flag": row["flag"],
                "test_code": row["test_code"],
                "name_key": row["name_key"],
            }
            for row in rows
        ]

    # -- imaging ----------------------------------------------------------
    async def create_study(
        self, *, actor: Actor, data: Mapping[str, Any]
    ) -> ImagingStudy:
        encounter = await self.repo.encounter(str(data.get("encounter_id") or ""))
        if encounter is None:
            raise AppError(404, "lab.encounter_not_found")
        modality = str(data.get("modality") or "").upper()
        if modality not in enums.IMAGING_MODALITIES:
            raise AppError(422, "imaging.modality_invalid", {"modality": modality})
        body_part = str(data.get("body_part") or "").strip()
        if not body_part:
            raise AppError(422, "imaging.body_part_required")
        performed_at = data.get("performed_at")
        if isinstance(performed_at, str):
            performed_at = naive_utc(
                datetime.fromisoformat(performed_at.replace("Z", "+00:00"))
            )
        elif isinstance(performed_at, datetime):
            performed_at = naive_utc(performed_at)
        else:
            performed_at = utcnow()
        report_id = data.get("report_id")
        if report_id and await self.repo.report(str(report_id)) is None:
            raise AppError(404, "report.not_found")
        study = ImagingStudy(
            id=new_ulid(),
            encounter_id=encounter.id,
            modality=modality,
            body_part=body_part,
            performed_at=performed_at,
            technician_id=data.get("technician_id") or actor.user_id,
            report_id=str(report_id) if report_id else None,
        )
        await self.repo.add_study(study)
        await self.audit.record(
            action="imaging.study_created",
            entity="imaging_study",
            entity_id=study.id,
            patient_id=encounter.patient_id,
            actor=actor,
            reason=f"{modality} {body_part}",
        )
        await self.session.commit()
        return study

    async def add_attachment(
        self, *, actor: Actor, study_id: str, data: Mapping[str, Any]
    ) -> ImagingAttachment:
        study = await self.repo.study(study_id)
        if study is None:
            raise AppError(404, "imaging.study_not_found")
        raw = str(data.get("content_base64") or "").strip()
        if raw.startswith("data:"):
            raw = raw.split(",", 1)[-1]
        try:
            payload = base64.b64decode(raw, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise AppError(422, "imaging.attachment_invalid_base64") from exc
        if not payload:
            raise AppError(422, "imaging.attachment_empty")
        if len(payload) > _MAX_ATTACHMENT_BYTES:
            raise AppError(
                422, "imaging.attachment_too_large", {"max_bytes": _MAX_ATTACHMENT_BYTES}
            )
        media_type = _media_type(payload)
        if media_type is None:
            raise AppError(422, "imaging.attachment_type_unsupported")
        extension = {"image/png": "png", "image/jpeg": "jpg", "application/pdf": "pdf"}[
            media_type
        ]
        path, digest = self.store.save(
            folder="imaging",
            name=f"study-{study.id}",
            data=payload,
            extension=extension,
        )
        attachment = ImagingAttachment(
            id=new_ulid(),
            study_id=study.id,
            storage_path=path,
            sha256=digest,
            media_type=media_type,
            created_at=datetime.now(UTC).replace(tzinfo=None),
            created_by=actor.user_id or "",
        )
        await self.repo.add_attachment(attachment)
        study.storage_path = path
        await self.session.flush()
        await self.audit.record(
            action="imaging.attachment_added",
            entity="imaging_study",
            entity_id=study.id,
            actor=actor,
            reason=f"sha256={digest[:16]}",
        )
        await self.session.commit()
        return attachment

    async def study_detail(self, study_id: str) -> dict[str, Any]:
        study = await self.repo.study(study_id)
        if study is None:
            raise AppError(404, "imaging.study_not_found")
        encounter = await self.repo.encounter(study.encounter_id)
        patient = (
            await self.repo.patient(encounter.patient_id) if encounter else None
        )
        return {
            "study": {
                "id": study.id,
                "encounter_id": study.encounter_id,
                "modality": study.modality,
                "body_part": study.body_part,
                "performed_at": study.performed_at,
                "technician_id": study.technician_id,
                "report_id": study.report_id,
            },
            "patient": {
                "patient_id": patient.id if patient else None,
                "chart_number": patient.chart_number if patient else None,
                "last_name": patient.last_name if patient else None,
                "first_name": patient.first_name if patient else None,
            },
            "attachments": [
                {
                    "id": attachment.id,
                    "storage_path": attachment.storage_path,
                    "sha256": attachment.sha256,
                    "media_type": attachment.media_type,
                    "created_at": attachment.created_at,
                }
                for attachment in await self.repo.attachments(study.id)
            ],
        }


__all__ = ["LabService"]
