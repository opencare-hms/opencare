# SPDX-License-Identifier: AGPL-3.0-or-later
"""Repository di radiologia (nessun commit).

Le liste tornano righe già ``join``-ate con paziente, esame, sala e referto:
la worklist viene costruita con una sola query invece di N+1.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Select, case, select
from sqlalchemy.ext.asyncio import AsyncSession

from opencare.db.models import (
    Encounter,
    ErAccess,
    Patient,
    RadiologyExam,
    RadiologyReport,
    RadiologyReportTemplate,
    RadiologyRequest,
    RadiologyStudy,
    Room,
    User,
)

RequestRow = tuple[
    RadiologyRequest,
    Patient,
    RadiologyExam,
    Room | None,
    User | None,
    RadiologyStudy | None,
    RadiologyReport | None,
]

OPEN_STATUSES = ("REQUESTED", "SCHEDULED", "ARRIVED", "IN_PROGRESS", "COMPLETED")

_PRIORITY_ORDER = case(
    (RadiologyRequest.priority == "STAT", 0),
    (RadiologyRequest.priority == "URGENT", 1),
    else_=2,
)


class RadiologyRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # -- catalogo ---------------------------------------------------------
    async def exams(self, *, active_only: bool = False) -> list[RadiologyExam]:
        statement = select(RadiologyExam).order_by(
            RadiologyExam.modality, RadiologyExam.name
        )
        if active_only:
            statement = statement.where(RadiologyExam.active.is_(True))
        return list((await self.session.scalars(statement)).all())

    async def exam(self, exam_id: str) -> RadiologyExam | None:
        return await self.session.get(RadiologyExam, exam_id)

    async def exam_by_code(self, code: str) -> RadiologyExam | None:
        return await self.session.scalar(
            select(RadiologyExam).where(RadiologyExam.code == code)
        )

    async def add_exam(self, exam: RadiologyExam) -> RadiologyExam:
        self.session.add(exam)
        await self.session.flush()
        return exam

    # -- anagrafiche di contorno -----------------------------------------
    async def patient(self, patient_id: str) -> Patient | None:
        return await self.session.get(Patient, patient_id)

    async def encounter(self, encounter_id: str) -> Encounter | None:
        return await self.session.get(Encounter, encounter_id)

    async def er_access(self, access_id: str) -> ErAccess | None:
        return await self.session.get(ErAccess, access_id)

    async def room(self, room_id: str) -> Room | None:
        return await self.session.get(Room, room_id)

    async def user(self, user_id: str) -> User | None:
        return await self.session.get(User, user_id)

    # -- richieste --------------------------------------------------------
    def _request_select(self) -> Select[RequestRow]:
        return (
            select(
                RadiologyRequest,
                Patient,
                RadiologyExam,
                Room,
                User,
                RadiologyStudy,
                RadiologyReport,
            )
            .join(Patient, Patient.id == RadiologyRequest.patient_id)
            .join(RadiologyExam, RadiologyExam.id == RadiologyRequest.exam_id)
            .outerjoin(Room, Room.id == RadiologyRequest.room_id)
            .outerjoin(User, User.id == RadiologyRequest.requested_by)
            .outerjoin(RadiologyStudy, RadiologyStudy.request_id == RadiologyRequest.id)
            .outerjoin(
                RadiologyReport, RadiologyReport.study_id == RadiologyStudy.id
            )
        )

    async def request(self, request_id: str) -> RadiologyRequest | None:
        return await self.session.get(RadiologyRequest, request_id)

    async def request_row(self, request_id: str) -> RequestRow | None:
        result = await self.session.execute(
            self._request_select().where(RadiologyRequest.id == request_id)
        )
        return result.first()

    async def add_request(self, request: RadiologyRequest) -> RadiologyRequest:
        self.session.add(request)
        await self.session.flush()
        return request

    async def request_rows(
        self,
        *,
        status: list[str] | None = None,
        priority: str | None = None,
        patient_id: str | None = None,
        encounter_id: str | None = None,
        er_access_id: str | None = None,
        modality: str | None = None,
        origin: str | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
        limit: int = 100,
    ) -> list[RequestRow]:
        statement = self._request_select()
        if status:
            statement = statement.where(RadiologyRequest.status.in_(status))
        if priority:
            statement = statement.where(RadiologyRequest.priority == priority)
        if patient_id:
            statement = statement.where(RadiologyRequest.patient_id == patient_id)
        if encounter_id:
            statement = statement.where(RadiologyRequest.encounter_id == encounter_id)
        if er_access_id:
            statement = statement.where(RadiologyRequest.er_access_id == er_access_id)
        if modality:
            statement = statement.where(RadiologyExam.modality == modality)
        if origin == "ER":
            statement = statement.where(RadiologyRequest.er_access_id.is_not(None))
        elif origin == "WARD":
            statement = statement.where(
                RadiologyRequest.er_access_id.is_(None),
                RadiologyRequest.encounter_id.is_not(None),
            )
        elif origin == "OUTPATIENT":
            statement = statement.where(
                RadiologyRequest.encounter_id.is_(None),
                RadiologyRequest.er_access_id.is_(None),
            )
        if date_from is not None:
            statement = statement.where(RadiologyRequest.requested_at >= date_from)
        if date_to is not None:
            statement = statement.where(RadiologyRequest.requested_at < date_to)
        statement = statement.order_by(
            _PRIORITY_ORDER, RadiologyRequest.requested_at.desc()
        ).limit(limit)
        return list((await self.session.execute(statement)).all())

    async def open_rows(self, *, limit: int = 200) -> list[RequestRow]:
        """Tutte le richieste non ancora chiuse: worklist del reparto."""
        return await self.request_rows(status=list(OPEN_STATUSES), limit=limit)

    async def patient_history(self, patient_id: str) -> list[RequestRow]:
        return await self.request_rows(patient_id=patient_id, limit=200)

    # -- studi ------------------------------------------------------------
    async def study_by_request(self, request_id: str) -> RadiologyStudy | None:
        return await self.session.scalar(
            select(RadiologyStudy).where(RadiologyStudy.request_id == request_id)
        )

    async def study(self, study_id: str) -> RadiologyStudy | None:
        return await self.session.get(RadiologyStudy, study_id)

    async def studies_by_orthanc_ids(
        self, orthanc_ids: list[str]
    ) -> list[RadiologyStudy]:
        if not orthanc_ids:
            return []
        statement = select(RadiologyStudy).where(
            RadiologyStudy.orthanc_study_id.in_(orthanc_ids)
        )
        return list((await self.session.scalars(statement)).all())

    async def study_by_orthanc_id(self, orthanc_id: str) -> RadiologyStudy | None:
        return await self.session.scalar(
            select(RadiologyStudy).where(
                RadiologyStudy.orthanc_study_id == orthanc_id
            )
        )

    async def add_study(self, study: RadiologyStudy) -> RadiologyStudy:
        self.session.add(study)
        await self.session.flush()
        return study

    async def accession_exists(self, accession_number: str) -> bool:
        return (
            await self.session.scalar(
                select(RadiologyStudy.id).where(
                    RadiologyStudy.accession_number == accession_number
                )
            )
        ) is not None

    # -- referti ----------------------------------------------------------
    async def report_by_study(self, study_id: str) -> RadiologyReport | None:
        return await self.session.scalar(
            select(RadiologyReport).where(RadiologyReport.study_id == study_id)
        )

    async def add_report(self, report: RadiologyReport) -> RadiologyReport:
        self.session.add(report)
        await self.session.flush()
        return report

    async def reports_awaiting_signature(self, *, limit: int = 100) -> list[RequestRow]:
        """Esami da refertare: prima gli immediati, poi gli urgenti, poi gli altri."""
        statement = (
            self._request_select()
            .where(
                RadiologyStudy.id.is_not(None),
                (RadiologyReport.id.is_(None)) | (RadiologyReport.status == "DRAFT"),
            )
            .order_by(_PRIORITY_ORDER, RadiologyStudy.performed_at)
            .limit(limit)
        )
        return list((await self.session.execute(statement)).all())

    async def previous_signed_reports(
        self, patient_id: str, *, exclude_study_id: str | None = None, limit: int = 10
    ) -> list[RequestRow]:
        """Ultimi referti firmati del paziente, dal più recente."""
        statement = (
            self._request_select()
            .where(
                RadiologyRequest.patient_id == patient_id,
                RadiologyReport.status == "FINAL",
            )
            .order_by(RadiologyStudy.performed_at.desc())
            .limit(limit + 1)
        )
        rows = list((await self.session.execute(statement)).all())
        if exclude_study_id:
            rows = [
                row
                for row in rows
                if row[5] is not None and row[5].id != exclude_study_id
            ]
        return rows[:limit]

    # -- modelli di referto -----------------------------------------------
    async def report_templates(
        self, *, modality: str | None = None
    ) -> list[RadiologyReportTemplate]:
        statement = select(RadiologyReportTemplate).order_by(
            RadiologyReportTemplate.name
        )
        if modality:
            statement = statement.where(
                (RadiologyReportTemplate.modality == modality)
                | (RadiologyReportTemplate.modality.is_(None))
            )
        return list((await self.session.scalars(statement)).all())

    async def report_template(self, template_id: str) -> RadiologyReportTemplate | None:
        return await self.session.get(RadiologyReportTemplate, template_id)

    async def add_report_template(
        self, template: RadiologyReportTemplate
    ) -> RadiologyReportTemplate:
        self.session.add(template)
        await self.session.flush()
        return template

    async def signed_reports(
        self, *, date_from: datetime, date_to: datetime
    ) -> list[tuple[datetime, datetime]]:
        statement = (
            select(RadiologyRequest.requested_at, RadiologyReport.signed_at)
            .join(RadiologyStudy, RadiologyStudy.request_id == RadiologyRequest.id)
            .join(RadiologyReport, RadiologyReport.study_id == RadiologyStudy.id)
            .where(
                RadiologyReport.status == "FINAL",
                RadiologyReport.signed_at.is_not(None),
                RadiologyReport.signed_at >= date_from,
                RadiologyReport.signed_at < date_to,
            )
        )
        return list((await self.session.execute(statement)).all())

    async def count_requests(
        self,
        *,
        statuses: list[str] | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
    ) -> int:
        statement = select(RadiologyRequest.id)
        if statuses:
            statement = statement.where(RadiologyRequest.status.in_(statuses))
        if date_from is not None:
            statement = statement.where(RadiologyRequest.requested_at >= date_from)
        if date_to is not None:
            statement = statement.where(RadiologyRequest.requested_at < date_to)
        return len(list((await self.session.scalars(statement)).all()))

    async def count_studies_performed(
        self, *, date_from: datetime, date_to: datetime
    ) -> int:
        statement = select(RadiologyStudy.id).where(
            RadiologyStudy.performed_at >= date_from,
            RadiologyStudy.performed_at < date_to,
        )
        return len(list((await self.session.scalars(statement)).all()))

    async def count_critical_pending(self) -> int:
        statement = select(RadiologyReport.id).where(
            RadiologyReport.critical_finding.is_(True),
            RadiologyReport.critical_notified_at.is_(None),
        )
        return len(list((await self.session.scalars(statement)).all()))

    async def counts_by_modality(
        self, *, date_from: datetime, date_to: datetime
    ) -> list[tuple[str, int]]:
        statement = (
            select(RadiologyExam.modality, RadiologyRequest.id)
            .join(RadiologyExam, RadiologyExam.id == RadiologyRequest.exam_id)
            .where(
                RadiologyRequest.requested_at >= date_from,
                RadiologyRequest.requested_at < date_to,
            )
        )
        rows = (await self.session.execute(statement)).all()
        buckets: dict[str, int] = {}
        for modality, _request_id in rows:
            buckets[modality] = buckets.get(modality, 0) + 1
        return sorted(buckets.items())

    async def counts_by_priority(
        self, *, date_from: datetime, date_to: datetime
    ) -> list[tuple[str, int]]:
        statement = select(RadiologyRequest.priority, RadiologyRequest.id).where(
            RadiologyRequest.requested_at >= date_from,
            RadiologyRequest.requested_at < date_to,
        )
        rows = (await self.session.execute(statement)).all()
        buckets: dict[str, int] = {}
        for priority, _request_id in rows:
            buckets[priority] = buckets.get(priority, 0) + 1
        return sorted(buckets.items())
