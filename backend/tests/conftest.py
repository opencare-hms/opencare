# SPDX-License-Identifier: AGPL-3.0-or-later
"""Fixture: database SQLite temporaneo, applicazione avviata, seed e client."""

from __future__ import annotations

from collections.abc import AsyncIterator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from opencare.api.app import create_app
from opencare.core.config import Settings
from opencare.db.base import Base
from opencare.db.patient_search import install_patient_search
from opencare.db.triggers import (
    initialize_chain_head,
    install_billing_triggers,
    install_bureaucracy_triggers,
    install_clinical_note_triggers,
    install_core_triggers,
    install_document_triggers,
    install_er_triggers,
    install_pharmacy_triggers,
    install_report_triggers,
)
from opencare.domain.actor import Actor
from opencare.services.seed import seed_core
from opencare.services.users import UserAdminService
from tests.support import (
    ADMIN_PASSWORD,
    ADMIN_USERNAME,
    TEST_KEY,
    USER_PASSWORD,
    login,
)


@pytest.fixture
def settings(tmp_path) -> Settings:
    database_path = (tmp_path / "opencare-test.db").as_posix()
    return Settings(
        _env_file=None,
        environment="test",
        master_key=TEST_KEY,
        database_url=f"sqlite+aiosqlite:///{database_path}",
        refresh_cookie_secure=False,
        allowed_origins=["http://testserver", "http://localhost:5173"],
        artifact_dir=(tmp_path / "artifacts").as_posix(),
        access_token_ttl_minutes=15,
        refresh_token_ttl_days=7,
        login_max_attempts=5,
        login_lockout_minutes=5,
    )


@pytest_asyncio.fixture
async def app(settings: Settings) -> AsyncIterator:
    application = create_app(settings)
    database = application.state.db
    async with database.engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
        await connection.run_sync(install_core_triggers)
        await connection.run_sync(install_patient_search)
        await connection.run_sync(install_clinical_note_triggers)
        await connection.run_sync(install_er_triggers)
        await connection.run_sync(install_report_triggers)
        await connection.run_sync(install_document_triggers)
        await connection.run_sync(install_bureaucracy_triggers)
        await connection.run_sync(install_pharmacy_triggers)
        await connection.run_sync(install_billing_triggers)
        await connection.run_sync(initialize_chain_head)
    async with database.session() as session:
        await seed_core(
            session,
            settings,
            admin_username=ADMIN_USERNAME,
            admin_password=ADMIN_PASSWORD,
        )
    yield application
    await database.dispose()


@pytest_asyncio.fixture
async def client(app) -> AsyncIterator[AsyncClient]:
    async with AsyncClient(
        transport=ASGITransport(app=app, raise_app_exceptions=False),
        base_url="http://testserver",
    ) as http_client:
        yield http_client


@pytest_asyncio.fixture
async def admin_client(client: AsyncClient) -> AsyncClient:
    response = await login(client)
    assert response.status_code == 200, response.text
    client.headers["Authorization"] = f"Bearer {response.json()['access_token']}"
    return client


@pytest_asyncio.fixture
async def user_factory(app, settings: Settings):
    async def _create(
        username: str,
        role_codes: list[str],
        *,
        password: str = USER_PASSWORD,
        email: str | None = None,
    ):
        async with app.state.db.session() as session:
            service = UserAdminService(session, settings)
            return await service.create_user(
                actor=Actor(user_id=None, role="test"),
                username=username,
                full_name="Utente di Prova",
                professional_role="MEDICO",
                password=password,
                email=email,
                role_codes=role_codes,
            )

    return _create
