# SPDX-License-Identifier: AGPL-3.0-or-later
"""Repository del dominio paziente (nessun commit, ADR-03)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import func, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from opencare.core.ids import new_ulid
from opencare.core.timeutil import utcnow
from opencare.db.models import (
    Patient,
    PatientAlert,
    PatientConsent,
    PatientIdentifier,
    PatientMerge,
    PatientNextOfKin,
    PatientStatus,
    PatientStatusHistory,
)


class PatientRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # -- anagrafica -------------------------------------------------------
    async def get(self, patient_id: str) -> Patient | None:
        return await self.session.get(Patient, patient_id)

    async def add(self, patient: Patient) -> Patient:
        self.session.add(patient)
        await self.session.flush()
        return patient

    async def find_by_fiscal_code(
        self, blind_index: str, *, exclude_id: str | None = None
    ) -> Patient | None:
        stmt = select(Patient).where(
            Patient.fiscal_code_bidx == blind_index,
            Patient.status.in_(("ACTIVE", "DECEASED")),
        )
        if exclude_id:
            stmt = stmt.where(Patient.id != exclude_id)
        return await self.session.scalar(stmt)

    async def find_identifier_owner(
        self, kind: str, blind_index: str, *, exclude_patient_id: str | None = None
    ) -> str | None:
        stmt = select(PatientIdentifier.patient_id).where(
            PatientIdentifier.kind == kind,
            PatientIdentifier.value_bidx == blind_index,
            PatientIdentifier.voided_at.is_(None),
        )
        if exclude_patient_id:
            stmt = stmt.where(PatientIdentifier.patient_id != exclude_patient_id)
        return await self.session.scalar(stmt)

    async def next_number(self, scope: str, year: int, prefix: str) -> int:
        """Numero progressivo per ambito/anno, senza buchi e senza corse."""
        await self.session.execute(
            text(
                "INSERT OR IGNORE INTO sequence_counters "
                "(id, scope, year, next_value, prefix, created_at, updated_at) "
                "VALUES (:id, :scope, :year, 1, :prefix, :now, :now)"
            ),
            {
                "id": new_ulid(),
                "scope": scope,
                "year": year,
                "prefix": prefix,
                "now": utcnow(),
            },
        )
        value = await self.session.scalar(
            text(
                "UPDATE sequence_counters SET next_value = next_value + 1 "
                "WHERE scope = :scope AND year = :year RETURNING next_value"
            ),
            {"scope": scope, "year": year},
        )
        return int(value) - 1

    # -- identificatori ---------------------------------------------------
    async def list_identifiers(
        self, patient_id: str, *, include_voided: bool = False
    ) -> list[PatientIdentifier]:
        stmt = select(PatientIdentifier).where(PatientIdentifier.patient_id == patient_id)
        if not include_voided:
            stmt = stmt.where(PatientIdentifier.voided_at.is_(None))
        stmt = stmt.order_by(PatientIdentifier.created_at)
        return list((await self.session.scalars(stmt)).all())

    async def get_identifier(self, identifier_id: str) -> PatientIdentifier | None:
        return await self.session.get(PatientIdentifier, identifier_id)

    async def add_identifier(self, identifier: PatientIdentifier) -> PatientIdentifier:
        self.session.add(identifier)
        await self.session.flush()
        return identifier

    # -- allerte ----------------------------------------------------------
    async def list_alerts(
        self, patient_id: str, *, active_only: bool = False
    ) -> list[PatientAlert]:
        stmt = select(PatientAlert).where(PatientAlert.patient_id == patient_id)
        if active_only:
            stmt = stmt.where(PatientAlert.active_to.is_(None))
        stmt = stmt.order_by(PatientAlert.active_from.desc())
        return list((await self.session.scalars(stmt)).all())

    async def get_alert(self, alert_id: str) -> PatientAlert | None:
        return await self.session.get(PatientAlert, alert_id)

    async def add_alert(self, alert: PatientAlert) -> PatientAlert:
        self.session.add(alert)
        await self.session.flush()
        return alert

    # -- consensi ---------------------------------------------------------
    async def list_consents(self, patient_id: str) -> list[PatientConsent]:
        stmt = (
            select(PatientConsent)
            .where(PatientConsent.patient_id == patient_id)
            .order_by(PatientConsent.granted_at.desc())
        )
        return list((await self.session.scalars(stmt)).all())

    async def active_consent(self, patient_id: str, kind: str) -> PatientConsent | None:
        stmt = (
            select(PatientConsent)
            .where(
                PatientConsent.patient_id == patient_id,
                PatientConsent.kind == kind,
                PatientConsent.granted.is_(True),
                PatientConsent.revoked_at.is_(None),
            )
            .order_by(PatientConsent.granted_at.desc())
        )
        return await self.session.scalar(stmt)

    async def add_consent(self, consent: PatientConsent) -> PatientConsent:
        self.session.add(consent)
        await self.session.flush()
        return consent

    # -- contatti ---------------------------------------------------------
    async def list_next_of_kin(self, patient_id: str) -> list[PatientNextOfKin]:
        stmt = (
            select(PatientNextOfKin)
            .where(PatientNextOfKin.patient_id == patient_id)
            .order_by(PatientNextOfKin.created_at)
        )
        return list((await self.session.scalars(stmt)).all())

    async def add_next_of_kin(self, kin: PatientNextOfKin) -> PatientNextOfKin:
        self.session.add(kin)
        await self.session.flush()
        return kin

    # -- stato ------------------------------------------------------------
    async def get_status(self, patient_id: str) -> PatientStatus | None:
        return await self.session.scalar(
            select(PatientStatus).where(PatientStatus.patient_id == patient_id)
        )

    async def add_status(self, status: PatientStatus) -> PatientStatus:
        self.session.add(status)
        await self.session.flush()
        return status

    async def list_status_history(
        self, patient_id: str, *, limit: int = 50
    ) -> list[PatientStatusHistory]:
        stmt = (
            select(PatientStatusHistory)
            .where(PatientStatusHistory.patient_id == patient_id)
            .order_by(PatientStatusHistory.from_at.desc())
            .limit(limit)
        )
        return list((await self.session.scalars(stmt)).all())

    async def open_history_row(self, patient_id: str) -> PatientStatusHistory | None:
        return await self.session.scalar(
            select(PatientStatusHistory)
            .where(
                PatientStatusHistory.patient_id == patient_id,
                PatientStatusHistory.to_at.is_(None),
            )
            .order_by(PatientStatusHistory.from_at.desc())
        )

    async def add_history(self, row: PatientStatusHistory) -> PatientStatusHistory:
        self.session.add(row)
        await self.session.flush()
        return row

    async def close_history(self, row_id: str, at: datetime) -> None:
        """Chiude un intervallo (unico UPDATE ammesso dallo storico)."""
        await self.session.execute(
            update(PatientStatusHistory)
            .where(PatientStatusHistory.id == row_id)
            .values(to_at=at)
        )

    # -- fusioni ----------------------------------------------------------
    async def add_merge(self, merge: PatientMerge) -> PatientMerge:
        self.session.add(merge)
        await self.session.flush()
        return merge

    async def get_merge(self, merge_id: str) -> PatientMerge | None:
        return await self.session.get(PatientMerge, merge_id)

    async def child_counts(self, patient_id: str) -> dict[str, int]:
        async def _count(model) -> int:  # noqa: ANN001
            value = await self.session.scalar(
                select(func.count()).select_from(model).where(model.patient_id == patient_id)
            )
            return int(value or 0)

        return {
            "identifiers": await _count(PatientIdentifier),
            "alerts": await _count(PatientAlert),
            "consents": await _count(PatientConsent),
            "next_of_kin": await _count(PatientNextOfKin),
        }

    async def reassign(self, model, ids: Sequence[str], patient_id: str) -> int:  # noqa: ANN001
        if not ids:
            return 0
        from sqlalchemy import update

        result = await self.session.execute(
            update(model).where(model.id.in_(list(ids))).values(patient_id=patient_id)
        )
        return int(result.rowcount or 0)

    async def delete_status_rows(self, patient_id: str) -> None:
        from sqlalchemy import delete

        await self.session.execute(
            delete(PatientStatus).where(PatientStatus.patient_id == patient_id)
        )
