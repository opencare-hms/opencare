# SPDX-License-Identifier: AGPL-3.0-or-later
"""Seed, coerenza del catalogo RBAC e cifratura a riposo dei contatti."""

from __future__ import annotations

from sqlalchemy import select, text

from opencare.core.crypto import get_encryptor
from opencare.db.models import Department, Organization, Permission, Role, User
from opencare.domain.rbac import PERMISSION_CODES, PERMISSION_SET, ROLE_DEFINITIONS
from opencare.services.seed import seed_core
from tests.support import ADMIN_PASSWORD, API


async def test_seed_creates_expected_catalog(app) -> None:
    async with app.state.db.session() as session:
        organization = await session.scalar(select(Organization))
        assert organization is not None
        assert organization.code == "SETUP01"
        assert organization.name == "Admin Setup"

        departments = list((await session.scalars(select(Department))).all())
        assert {department.code for department in departments} >= {"PS", "MED", "CHIR"}

        roles = list((await session.scalars(select(Role))).all())
        assert len(roles) == len(ROLE_DEFINITIONS)
        assert all(role.is_system for role in roles)

        permissions = list((await session.scalars(select(Permission))).all())
        assert {permission.code for permission in permissions} == PERMISSION_SET


def test_every_role_permission_exists_in_catalog() -> None:
    for role in ROLE_DEFINITIONS:
        unknown = sorted(set(role.permissions) - PERMISSION_SET)
        assert not unknown, f"ruolo {role.code} usa permessi sconosciuti: {unknown}"
        assert len(set(role.permissions)) == len(role.permissions)


def test_catalog_has_no_duplicates() -> None:
    assert len(PERMISSION_CODES) == len(PERMISSION_SET)


async def test_seed_is_idempotent(app, settings) -> None:
    async with app.state.db.session() as session:
        result = await seed_core(
            session,
            settings,
            admin_username="admin",
            admin_password=ADMIN_PASSWORD,
        )
    assert result.permissions_created == 0
    assert result.roles_created == 0
    assert result.admin_password is None
    async with app.state.db.session() as session:
        assert len(list((await session.scalars(select(Role))).all())) == len(
            ROLE_DEFINITIONS
        )


async def test_contacts_are_encrypted_at_rest(admin_client, app) -> None:
    response = await admin_client.post(
        f"{API}/admin/users",
        json={
            "username": "mario.rossi",
            "full_name": "Mario Rossi",
            "professional_role": "MEDICO",
            "email": "Mario.Rossi@Example.IT",
            "phone": "+39 095 123456",
            "license_number": "MI-12345",
            "role_codes": ["er_doctor"],
        },
    )
    assert response.status_code == 201, response.text
    user_id = response.json()["user"]["id"]

    async with app.state.db.session() as session:
        row = (
            await session.execute(
                text(
                    "SELECT email_enc, email_bidx, phone_enc, license_number_enc "
                    "FROM users WHERE id = :user_id"
                ),
                {"user_id": user_id},
            )
        ).one()

    crypto = get_encryptor()
    assert row.email_enc.startswith("v1.")
    assert "Mario.Rossi@Example.IT" not in row.email_enc
    assert row.email_bidx == crypto.blind_index_email("mario.rossi@example.it")
    assert row.phone_enc.startswith("v1.")
    assert row.license_number_enc.startswith("v1.")

    # Il valore cifrato torna in chiaro solo attraverso il tipo SQLAlchemy.
    async with app.state.db.session() as session:
        user = await session.get(User, user_id)
        assert user is not None
        assert user.email == "Mario.Rossi@Example.IT"
        assert user.phone == "+39 095 123456"
