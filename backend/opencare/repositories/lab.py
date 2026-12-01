# SPDX-License-Identifier: AGPL-3.0-or-later
"""Repository di laboratorio e diagnostica (nessun commit)."""

from __future__ import annotations

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from opencare.db.models import (
    Encounter,
    ErAccess,
    ImagingAttachment,
    ImagingStudy,
    LabReferenceRange,
    LabResult,
    LabTest,
    Patient,
    Report,
    ServiceRequest,
    ServiceRequestItem,
)


class LabRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # -- catalogo ---------------------------------------------------------
    async def tests(self) -> list[LabTest]:
        return list(
            (await self.session.scalars(select(LabTest).order_by(LabTest.code))).all()
        )

    async def test(self, test_id: str) -> LabTest | None:
        return await self.session.get(LabTest, test_id)

    async def test_by_code(self, code: str) -> LabTest | None:
        return await self.session.scalar(select(LabTest).where(LabTest.code == code))

    async def add_test(self, test: LabTest) -> LabTest:
        self.session.add(test)
        await self.session.flush()
        return test

    async def ranges(self, test_id: str) -> list[LabReferenceRange]:
        return list(
            (
                await self.session.scalars(
                    select(LabReferenceRange)
                    .where(LabReferenceRange.lab_test_id == test_id)
                    .order_by(LabReferenceRange.sex, LabReferenceRange.age_min)
                )
            ).all()
        )

    async def add_range(self, item: LabReferenceRange) -> LabReferenceRange:
        self.session.add(item)
        await self.session.flush()
        return item

    # -- richieste --------------------------------------------------------
    async def request(self, request_id: str) -> ServiceRequest | None:
        return await self.session.get(ServiceRequest, request_id)

    async def add_request(self, request: ServiceRequest) -> ServiceRequest:
        self.session.add(request)
        await self.session.flush()
        return request

    async def add_items(self, items: list[ServiceRequestItem]) -> None:
        self.session.add_all(items)
        await self.session.flush()

    async def items(self, request_id: str) -> list[ServiceRequestItem]:
        return list(
            (
                await self.session.scalars(
                    select(ServiceRequestItem)
                    .where(ServiceRequestItem.request_id == request_id)
                    .order_by(ServiceRequestItem.created_at)
                )
            ).all()
        )

    async def item(self, item_id: str) -> ServiceRequestItem | None:
        return await self.session.get(ServiceRequestItem, item_id)

    async def worklist(
        self, *, kind: str | None, status: str | None, limit: int
    ) -> list[dict]:
        clauses = ["1 = 1"]
        params: dict[str, object] = {"limit": limit}
        if kind:
            clauses.append("r.kind = :kind")
            params["kind"] = kind
        if status:
            clauses.append("r.status = :status")
            params["status"] = status
        else:
            clauses.append("r.status NOT IN ('VALIDATED', 'DELIVERED', 'CANCELLED')")
        result = await self.session.execute(
            text(
                "SELECT r.id, r.encounter_id, r.kind, r.priority, r.status, "
                "r.requested_at, r.triage_priority, r.clinical_question_enc, "
                "e.patient_id, p.chart_number, p.last_name, p.first_name, "
                "(SELECT COUNT(*) FROM service_request_items i "
                " WHERE i.request_id = r.id) AS items_count "
                "FROM service_requests r "
                "LEFT JOIN encounters e ON e.id = r.encounter_id "
                "LEFT JOIN patients p ON p.id = e.patient_id "
                f"WHERE {' AND '.join(clauses)} "
                "ORDER BY CASE r.priority WHEN 'STAT' THEN 0 WHEN 'URGENT' THEN 1 "
                "ELSE 2 END, r.requested_at LIMIT :limit"
            ),
            params,
        )
        return [dict(row) for row in result.mappings()]

    async def request_detail_rows(self, request_id: str) -> list[dict]:
        result = await self.session.execute(
            text(
                "SELECT i.id AS item_id, i.status AS item_status, i.specimen_barcode, "
                "i.collected_at, t.id AS test_id, t.code AS test_code, "
                "t.name_key, t.unit, t.result_type, "
                "l.id AS result_id, l.value_numeric, l.value_text_enc, l.flag, "
                "l.reference_snapshot, l.resulted_at, l.validated_at "
                "FROM service_request_items i "
                "JOIN lab_tests t ON t.id = i.lab_test_id "
                "LEFT JOIN lab_results l ON l.request_item_id = i.id "
                "WHERE i.request_id = :request_id "
                "ORDER BY t.code"
            ),
            {"request_id": request_id},
        )
        return [dict(row) for row in result.mappings()]

    # -- risultati --------------------------------------------------------
    async def result_for_item(self, item_id: str) -> LabResult | None:
        return await self.session.scalar(
            select(LabResult).where(LabResult.request_item_id == item_id)
        )

    async def results_for_request(self, request_id: str) -> list[LabResult]:
        stmt = (
            select(LabResult)
            .join(
                ServiceRequestItem,
                ServiceRequestItem.id == LabResult.request_item_id,
            )
            .where(ServiceRequestItem.request_id == request_id)
            .order_by(LabResult.resulted_at)
        )
        return list((await self.session.scalars(stmt)).all())

    async def add_result(self, result: LabResult) -> LabResult:
        self.session.add(result)
        await self.session.flush()
        return result

    async def series(self, *, patient_id: str, test_code: str, limit: int) -> list[dict]:
        result = await self.session.execute(
            text(
                "SELECT l.resulted_at, l.value_numeric, l.value_text_enc, l.unit, "
                "l.flag, t.code AS test_code, t.name_key "
                "FROM lab_results l "
                "JOIN service_request_items i ON i.id = l.request_item_id "
                "JOIN service_requests r ON r.id = i.request_id "
                "JOIN lab_tests t ON t.id = i.lab_test_id "
                "JOIN encounters e ON e.id = r.encounter_id "
                "WHERE e.patient_id = :patient_id AND t.code = :code "
                "ORDER BY l.resulted_at DESC LIMIT :limit"
            ),
            {"patient_id": patient_id, "code": test_code, "limit": limit},
        )
        return [dict(row) for row in reversed(result.mappings().all())]

    # -- riferimenti ------------------------------------------------------
    async def encounter(self, encounter_id: str) -> Encounter | None:
        return await self.session.get(Encounter, encounter_id)

    async def er_access(self, access_id: str) -> ErAccess | None:
        return await self.session.get(ErAccess, access_id)

    async def patient(self, patient_id: str) -> Patient | None:
        return await self.session.get(Patient, patient_id)

    async def report(self, report_id: str) -> Report | None:
        return await self.session.get(Report, report_id)

    # -- imaging ----------------------------------------------------------
    async def add_study(self, study: ImagingStudy) -> ImagingStudy:
        self.session.add(study)
        await self.session.flush()
        return study

    async def study(self, study_id: str) -> ImagingStudy | None:
        return await self.session.get(ImagingStudy, study_id)

    async def add_attachment(self, attachment: ImagingAttachment) -> ImagingAttachment:
        self.session.add(attachment)
        await self.session.flush()
        return attachment

    async def attachments(self, study_id: str) -> list[ImagingAttachment]:
        return list(
            (
                await self.session.scalars(
                    select(ImagingAttachment)
                    .where(ImagingAttachment.study_id == study_id)
                    .order_by(ImagingAttachment.created_at)
                )
            ).all()
        )


__all__ = ["LabRepository"]
