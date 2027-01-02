# SPDX-License-Identifier: AGPL-3.0-or-later
"""Elenchi di riferimento leggibili da ogni utente autenticato.

Reparti, sale, colleghi e catalogo farmaci servono a molte schede cliniche
(ricovero, PS, ambulatorio, radiologia, referti). Non sono dati amministrativi:
qui sono esposti in sola lettura e con i soli campi utili a compilare un menu a
tendina, senza aprire le pagine di amministrazione.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from opencare.api.deps import get_authentication, get_session
from opencare.db.models import Department, PharmacyItem, Room, User
from opencare.services.auth import Authentication

router = APIRouter(prefix="/reference", tags=["reference"])


@router.get("/departments")
async def reference_departments(
    authentication: Authentication = Depends(get_authentication),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, Any]]:
    del authentication
    rows = (
        await session.scalars(select(Department).order_by(Department.name))
    ).all()
    return [
        {
            "id": row.id,
            "code": row.code,
            "name": row.name,
            "kind": row.kind,
            "is_er": row.is_er,
            "active": row.active,
        }
        for row in rows
    ]


@router.get("/rooms")
async def reference_rooms(
    authentication: Authentication = Depends(get_authentication),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, Any]]:
    del authentication
    rows = (await session.scalars(select(Room).order_by(Room.name))).all()
    return [
        {
            "id": row.id,
            "department_id": row.department_id,
            "code": row.code,
            "name": row.name,
            "kind": row.kind,
            "active": row.active,
        }
        for row in rows
    ]


@router.get("/users")
async def reference_users(
    authentication: Authentication = Depends(get_authentication),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, Any]]:
    del authentication
    rows = (
        await session.scalars(
            select(User).where(User.active.is_(True)).order_by(User.full_name)
        )
    ).all()
    return [
        {
            "id": row.id,
            "username": row.username,
            "full_name": row.full_name,
            "professional_role": row.professional_role,
        }
        for row in rows
    ]


@router.get("/drugs")
async def reference_drugs(
    authentication: Authentication = Depends(get_authentication),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, Any]]:
    del authentication
    rows = (
        await session.scalars(
            select(PharmacyItem)
            .where(PharmacyItem.active.is_(True))
            .order_by(PharmacyItem.name)
        )
    ).all()
    return [
        {
            "id": row.id,
            "code": row.code,
            "name": row.name,
            "unit": row.unit,
        }
        for row in rows
    ]
