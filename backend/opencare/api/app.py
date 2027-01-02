# SPDX-License-Identifier: AGPL-3.0-or-later
"""Factory dell'applicazione FastAPI."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from opencare import __version__
from opencare.api.deps import get_session
from opencare.api.errors import install_error_handlers
from opencare.api.middleware import OriginCheckMiddleware, RequestContextMiddleware
from opencare.api.routers import (
    admin_audit,
    admin_config,
    admin_security,
    admin_structures,
    admin_users,
    adt,
    auth,
    billing,
    bureaucracy,
    documents,
    er,
    lab,
    maternal,
    opd,
    patients,
    pharmacy,
    procedures,
    radiology,
    reference,
    reports,
    screening,
    stats,
    status,
    surgery,
    vpn,
    ward,
)
from opencare.core.config import Settings, get_settings
from opencare.core.crypto import Encryptor, KeyRing, configure_crypto
from opencare.db.session import Database

logger = logging.getLogger("opencare")


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_crypto(
        Encryptor(KeyRing.from_base64(settings.master_key.get_secret_value()))
    )
    database = Database(settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI):  # noqa: ANN202
        logger.info(
            "OpenCare %s avviato (ambiente=%s)", __version__, settings.environment
        )
        yield
        await database.dispose()

    prefix = settings.api_prefix
    docs_enabled = settings.api_docs_enabled
    app = FastAPI(
        title="OpenCare API",
        version=__version__,
        description="Gestionale ospedaliero open source — API REST",
        lifespan=lifespan,
        docs_url=f"{prefix}/docs" if docs_enabled else None,
        redoc_url=None,
        openapi_url=f"{prefix}/openapi.json" if docs_enabled else None,
    )
    app.state.settings = settings
    app.state.db = database

    install_error_handlers(app)

    app.add_middleware(OriginCheckMiddleware, settings=settings)
    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
        allow_headers=[
            "Authorization",
            "Content-Type",
            "X-CSRF-Token",
            "X-Request-ID",
            "Idempotency-Key",
        ],
        expose_headers=["X-Request-ID"],
    )

    app.include_router(auth.router, prefix=prefix)
    app.include_router(admin_users.router, prefix=prefix)
    app.include_router(admin_structures.router, prefix=prefix)
    app.include_router(admin_audit.router, prefix=prefix)
    app.include_router(admin_security.router, prefix=prefix)
    app.include_router(patients.router, prefix=prefix)
    app.include_router(adt.router, prefix=prefix)
    app.include_router(er.router, prefix=prefix)
    app.include_router(reports.router, prefix=prefix)
    app.include_router(documents.router, prefix=prefix)
    app.include_router(documents.templates_router, prefix=prefix)
    app.include_router(bureaucracy.router, prefix=prefix)
    app.include_router(status.router, prefix=prefix)
    app.include_router(opd.router, prefix=prefix)
    app.include_router(lab.router, prefix=prefix)
    app.include_router(lab.imaging_router, prefix=prefix)
    app.include_router(radiology.router, prefix=prefix)
    app.include_router(reference.router, prefix=prefix)
    app.include_router(pharmacy.router, prefix=prefix)
    app.include_router(maternal.router, prefix=prefix)
    app.include_router(maternal.vaccination_router, prefix=prefix)
    app.include_router(screening.router, prefix=prefix)
    app.include_router(surgery.router, prefix=prefix)
    app.include_router(procedures.router, prefix=prefix)
    app.include_router(ward.router, prefix=prefix)
    app.include_router(vpn.router, prefix=prefix)
    app.include_router(billing.router, prefix=prefix)
    app.include_router(billing.catalog_router, prefix=prefix)
    app.include_router(stats.router, prefix=prefix)
    app.include_router(admin_config.router, prefix=prefix)

    @app.get(f"{prefix}/health", tags=["system"])
    async def health(session: AsyncSession = Depends(get_session)) -> dict[str, str]:
        await session.execute(text("SELECT 1"))
        return {"status": "ok", "version": __version__}

    return app
