# SPDX-License-Identifier: AGPL-3.0-or-later
"""Query di materno-infantile e vaccinazioni."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from opencare.db.models import (
    Delivery,
    Encounter,
    Newborn,
    Patient,
    Pregnancy,
    PrenatalVisit,
    Vaccination,
    VaccinationCertificate,
    Vaccine,
)


class MaternalRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def patient(self, patient_id: str) -> Patient | None:
        return await self.session.get(Patient, patient_id)

    async def encounter(self, encounter_id: str) -> Encounter | None:
        return await self.session.get(Encounter, encounter_id)

    async def pregnancy(self, pregnancy_id: str) -> Pregnancy | None:
        return await self.session.get(Pregnancy, pregnancy_id)

    async def active_pregnancy(self, patient_id: str) -> Pregnancy | None:
        return await self.session.scalar(
            select(Pregnancy)
            .where(Pregnancy.patient_id == patient_id, Pregnancy.status == "ACTIVE")
            .order_by(Pregnancy.started_at.desc())
            .limit(1)
        )

    async def add_pregnancy(self, pregnancy: Pregnancy) -> None:
        self.session.add(pregnancy)

    async def visits(self, pregnancy_id: str) -> list[PrenatalVisit]:
        return list(
            (
                await self.session.scalars(
                    select(PrenatalVisit)
                    .where(PrenatalVisit.pregnancy_id == pregnancy_id)
                    .order_by(PrenatalVisit.visited_at)
                )
            ).all()
        )

    async def add_visit(self, visit: PrenatalVisit) -> None:
        self.session.add(visit)

    async def delivery(self, delivery_id: str) -> Delivery | None:
        return await self.session.get(Delivery, delivery_id)

    async def delivery_by_pregnancy(self, pregnancy_id: str) -> Delivery | None:
        return await self.session.scalar(
            select(Delivery).where(Delivery.pregnancy_id == pregnancy_id)
        )

    async def add_delivery(self, delivery: Delivery) -> None:
        self.session.add(delivery)

    async def newborns(self, delivery_id: str) -> list[Newborn]:
        return list(
            (
                await self.session.scalars(
                    select(Newborn)
                    .where(Newborn.delivery_id == delivery_id)
                    .order_by(Newborn.id)
                )
            ).all()
        )

    async def add_newborn(self, newborn: Newborn) -> None:
        self.session.add(newborn)

    async def vaccines(self, *, active_only: bool = False) -> list[Vaccine]:
        query = select(Vaccine).order_by(Vaccine.code)
        if active_only:
            query = query.where(Vaccine.active.is_(True))
        return list((await self.session.scalars(query)).all())

    async def vaccine(self, vaccine_id: str) -> Vaccine | None:
        return await self.session.get(Vaccine, vaccine_id)

    async def vaccine_by_code(self, code: str) -> Vaccine | None:
        return await self.session.scalar(select(Vaccine).where(Vaccine.code == code))

    async def add_vaccine(self, vaccine: Vaccine) -> None:
        self.session.add(vaccine)

    async def vaccination(
        self, patient_id: str, vaccine_id: str, dose: int
    ) -> Vaccination | None:
        return await self.session.scalar(
            select(Vaccination).where(
                Vaccination.patient_id == patient_id,
                Vaccination.vaccine_id == vaccine_id,
                Vaccination.dose_number == dose,
            )
        )

    async def vaccinations(
        self, *, patient_id: str | None = None, limit: int = 200
    ) -> list[dict]:
        query = (
            select(
                Vaccination.id,
                Vaccination.patient_id,
                Vaccination.dose_number,
                Vaccination.administered_on,
                Vaccination.lot_number,
                Vaccination.site,
                Vaccination.administered_by,
                Vaccination.notes_enc,
                Vaccine.id.label("vaccine_id"),
                Vaccine.code.label("vaccine_code"),
                Vaccine.name_key,
            )
            .join(Vaccine, Vaccine.id == Vaccination.vaccine_id)
            .order_by(Vaccination.administered_on.desc())
            .limit(limit)
        )
        if patient_id:
            query = query.where(Vaccination.patient_id == patient_id)
        rows = (await self.session.execute(query)).mappings().all()
        return [dict(row) for row in rows]

    async def add_vaccination(self, vaccination: Vaccination) -> None:
        self.session.add(vaccination)

    async def last_vaccination(
        self, patient_id: str, vaccine_id: str
    ) -> Vaccination | None:
        return await self.session.scalar(
            select(Vaccination)
            .where(
                Vaccination.patient_id == patient_id,
                Vaccination.vaccine_id == vaccine_id,
            )
            .order_by(Vaccination.dose_number.desc())
            .limit(1)
        )

    async def vaccinated_patients(self) -> list[str]:
        return list(
            (
                await self.session.scalars(
                    select(Vaccination.patient_id).distinct().order_by(Vaccination.patient_id)
                )
            ).all()
        )

    async def count_vaccinations(self, patient_id: str) -> int:
        return int(
            await self.session.scalar(
                select(func.count(Vaccination.id)).where(
                    Vaccination.patient_id == patient_id
                )
            )
            or 0
        )

    async def add_certificate(self, certificate: VaccinationCertificate) -> None:
        self.session.add(certificate)

    async def certificates(self, patient_id: str) -> list[VaccinationCertificate]:
        return list(
            (
                await self.session.scalars(
                    select(VaccinationCertificate)
                    .where(VaccinationCertificate.patient_id == patient_id)
                    .order_by(VaccinationCertificate.issued_at.desc())
                )
            ).all()
        )
