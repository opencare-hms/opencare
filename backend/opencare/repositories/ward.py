# SPDX-License-Identifier: AGPL-3.0-or-later
"""Repository della degenza: consulenze, terapia, bilancio, score, social."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from opencare.db.models import (
    Admission,
    AdmissionConsultation,
    BulletinPost,
    ChatMessage,
    ClinicalScore,
    Encounter,
    FluidBalance,
    Patient,
    SurgeryFluid,
    SurgeryItemCount,
    SurgeryMaterial,
    SurgeryMedication,
    SurgeryObservation,
    TherapyAdministration,
    TherapyPrescription,
    UserDashboardPreference,
)


class WardRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def admission_context(
        self, admission_id: str
    ) -> tuple[Admission, Encounter, Patient] | None:
        row = (
            await self.session.execute(
                select(Admission, Encounter, Patient)
                .join(Encounter, Encounter.id == Admission.encounter_id)
                .join(Patient, Patient.id == Encounter.patient_id)
                .where(Admission.id == admission_id)
            )
        ).first()
        return (row[0], row[1], row[2]) if row else None

    # -- consulenze ---------------------------------------------------------
    async def consultations(self, admission_id: str) -> list[AdmissionConsultation]:
        return list(
            (
                await self.session.scalars(
                    select(AdmissionConsultation)
                    .where(AdmissionConsultation.admission_id == admission_id)
                    .order_by(AdmissionConsultation.requested_at.desc())
                )
            ).all()
        )

    async def consultation(self, consultation_id: str) -> AdmissionConsultation | None:
        return await self.session.get(AdmissionConsultation, consultation_id)

    async def add_consultation(self, row: AdmissionConsultation) -> AdmissionConsultation:
        self.session.add(row)
        await self.session.flush()
        return row

    # -- terapia ------------------------------------------------------------
    async def prescriptions(self, admission_id: str) -> list[TherapyPrescription]:
        return list(
            (
                await self.session.scalars(
                    select(TherapyPrescription)
                    .where(TherapyPrescription.admission_id == admission_id)
                    .order_by(
                        TherapyPrescription.active.desc(),
                        TherapyPrescription.created_at.desc(),
                    )
                )
            ).all()
        )

    async def prescription(self, prescription_id: str) -> TherapyPrescription | None:
        return await self.session.get(TherapyPrescription, prescription_id)

    async def add_prescription(self, row: TherapyPrescription) -> TherapyPrescription:
        self.session.add(row)
        await self.session.flush()
        return row

    async def administrations(
        self,
        admission_id: str,
        *,
        day_start: datetime | None = None,
        day_end: datetime | None = None,
    ) -> list[TherapyAdministration]:
        stmt = select(TherapyAdministration).where(
            TherapyAdministration.admission_id == admission_id
        )
        if day_start is not None and day_end is not None:
            stmt = stmt.where(
                TherapyAdministration.scheduled_for >= day_start,
                TherapyAdministration.scheduled_for < day_end,
            )
        stmt = stmt.order_by(TherapyAdministration.scheduled_for.desc())
        return list((await self.session.scalars(stmt)).all())

    async def add_administration(self, row: TherapyAdministration) -> TherapyAdministration:
        self.session.add(row)
        await self.session.flush()
        return row

    # -- bilancio idrico ----------------------------------------------------
    async def fluid_balances(self, admission_id: str, limit: int = 200) -> list[FluidBalance]:
        return list(
            (
                await self.session.scalars(
                    select(FluidBalance)
                    .where(FluidBalance.admission_id == admission_id)
                    .order_by(FluidBalance.recorded_at.desc())
                    .limit(limit)
                )
            ).all()
        )

    async def add_fluid_balance(self, row: FluidBalance) -> FluidBalance:
        self.session.add(row)
        await self.session.flush()
        return row

    # -- score --------------------------------------------------------------
    async def scores(self, admission_id: str) -> list[ClinicalScore]:
        return list(
            (
                await self.session.scalars(
                    select(ClinicalScore)
                    .where(ClinicalScore.admission_id == admission_id)
                    .order_by(ClinicalScore.recorded_at.desc())
                )
            ).all()
        )

    async def add_score(self, row: ClinicalScore) -> ClinicalScore:
        self.session.add(row)
        await self.session.flush()
        return row

    # -- social / preferenze ------------------------------------------------
    async def chat_messages(
        self, *, department_id: str | None, limit: int = 100
    ) -> list[ChatMessage]:
        stmt = select(ChatMessage).order_by(ChatMessage.created_at.desc()).limit(limit)
        if department_id:
            stmt = stmt.where(ChatMessage.department_id == department_id)
        return list((await self.session.scalars(stmt)).all())

    async def add_chat_message(self, row: ChatMessage) -> ChatMessage:
        self.session.add(row)
        await self.session.flush()
        return row

    async def bulletin_posts(self, limit: int = 100) -> list[BulletinPost]:
        return list(
            (
                await self.session.scalars(
                    select(BulletinPost)
                    .order_by(BulletinPost.pinned.desc(), BulletinPost.created_at.desc())
                    .limit(limit)
                )
            ).all()
        )

    async def add_bulletin_post(self, row: BulletinPost) -> BulletinPost:
        self.session.add(row)
        await self.session.flush()
        return row

    async def bulletin_post(self, post_id: str) -> BulletinPost | None:
        return await self.session.get(BulletinPost, post_id)

    async def dashboard_pref(self, user_id: str) -> UserDashboardPreference | None:
        return await self.session.get(UserDashboardPreference, user_id)

    async def add_dashboard_pref(self, row: UserDashboardPreference) -> UserDashboardPreference:
        self.session.add(row)
        await self.session.flush()
        return row

    # -- blocco operatorio --------------------------------------------------
    async def surgery_observations(self, procedure_id: str) -> list[SurgeryObservation]:
        return list(
            (
                await self.session.scalars(
                    select(SurgeryObservation)
                    .where(SurgeryObservation.procedure_id == procedure_id)
                    .order_by(SurgeryObservation.measured_at.desc())
                )
            ).all()
        )

    async def surgery_medications(self, procedure_id: str) -> list[SurgeryMedication]:
        return list(
            (
                await self.session.scalars(
                    select(SurgeryMedication)
                    .where(SurgeryMedication.procedure_id == procedure_id)
                    .order_by(SurgeryMedication.administered_at.desc())
                )
            ).all()
        )

    async def surgery_fluids(self, procedure_id: str) -> list[SurgeryFluid]:
        return list(
            (
                await self.session.scalars(
                    select(SurgeryFluid)
                    .where(SurgeryFluid.procedure_id == procedure_id)
                    .order_by(SurgeryFluid.recorded_at.desc())
                )
            ).all()
        )

    async def surgery_materials(self, procedure_id: str) -> list[SurgeryMaterial]:
        return list(
            (
                await self.session.scalars(
                    select(SurgeryMaterial)
                    .where(SurgeryMaterial.procedure_id == procedure_id)
                    .order_by(SurgeryMaterial.created_at.desc())
                )
            ).all()
        )

    async def surgery_item_counts(self, procedure_id: str) -> list[SurgeryItemCount]:
        return list(
            (
                await self.session.scalars(
                    select(SurgeryItemCount)
                    .where(SurgeryItemCount.procedure_id == procedure_id)
                    .order_by(SurgeryItemCount.created_at.desc())
                )
            ).all()
        )

    # -- qualità / ICU ------------------------------------------------------
    async def admission_activity(
        self, admission_id: str, encounter_id: str, patient_id: str
    ) -> dict:
        row = (
            await self.session.execute(
                text(
                    """
                    SELECT
                      (SELECT COUNT(*) FROM diagnoses
                        WHERE encounter_id = :encounter_id) AS diagnoses,
                      (SELECT COUNT(*) FROM interventions
                        WHERE admission_id = :admission_id) AS interventions,
                      (SELECT COUNT(*) FROM clinical_notes
                        WHERE encounter_id = :encounter_id) AS notes,
                      (SELECT COUNT(*) FROM observations
                        WHERE encounter_id = :encounter_id) AS observations,
                      (SELECT COUNT(*) FROM admission_procedures
                        WHERE admission_id = :admission_id) AS procedures,
                      (SELECT COUNT(*) FROM clinical_documents
                        WHERE encounter_id = :encounter_id) AS documents,
                      (SELECT COUNT(*) FROM clinical_documents
                        WHERE encounter_id = :encounter_id
                          AND kind = 'DISCHARGE_LETTER') AS discharge_letters,
                      (SELECT COUNT(*) FROM patient_consents
                        WHERE patient_id = :patient_id AND granted = 1
                          AND revoked_at IS NULL) AS consents,
                      (SELECT COUNT(*) FROM admission_consultations
                        WHERE admission_id = :admission_id
                          AND status = 'REQUESTED') AS pending_consultations
                    """
                ),
                {
                    "admission_id": admission_id,
                    "encounter_id": encounter_id,
                    "patient_id": patient_id,
                },
            )
        ).mappings()
        return dict(row.first() or {})

    async def icu_patients(self) -> list[dict]:
        rows = (
            await self.session.execute(
                text(
                    """
                    SELECT a.id AS admission_id, a.admitted_at, a.encounter_id,
                           p.id AS patient_id, p.chart_number, p.last_name, p.first_name,
                           d.id AS department_id, d.code AS department_code,
                           d.name AS department_name,
                           r.code AS room_code, b.code AS bed_code
                    FROM admissions a
                    JOIN encounters e ON e.id = a.encounter_id
                    JOIN patients p ON p.id = e.patient_id
                    JOIN departments d ON d.id = e.department_id
                    LEFT JOIN bed_assignments ba ON ba.admission_id = a.id AND ba.to_at IS NULL
                    LEFT JOIN beds b ON b.id = ba.bed_id
                    LEFT JOIN rooms r ON r.id = b.room_id
                    WHERE d.kind = 'ICU' AND a.discharged_at IS NULL
                    ORDER BY d.name, r.code, b.code
                    """
                )
            )
        ).mappings()
        return [dict(row) for row in rows]

    async def latest_observation(self, encounter_id: str) -> dict | None:
        row = (
            await self.session.execute(
                text(
                    """
                    SELECT values_json_enc, news2_score, measured_at
                    FROM observations
                    WHERE encounter_id = :encounter_id
                    ORDER BY measured_at DESC
                    LIMIT 1
                    """
                ),
                {"encounter_id": encounter_id},
            )
        ).mappings().first()
        return dict(row) if row else None
