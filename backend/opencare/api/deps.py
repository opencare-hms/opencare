# SPDX-License-Identifier: AGPL-3.0-or-later
"""Dipendenze FastAPI: sessione, configurazione, autenticazione, permessi."""

from __future__ import annotations

from collections.abc import AsyncIterator

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from opencare.core.config import Settings
from opencare.core.errors import AppError
from opencare.db.session import Database
from opencare.services.admin_config import AdminConfigService
from opencare.services.adt import AdtService
from opencare.services.auth import Authentication, AuthService
from opencare.services.billing import BillingService
from opencare.services.btg import BreakGlassService
from opencare.services.bureaucracy import BureaucracyService
from opencare.services.documents import DocumentService
from opencare.services.er import ErService
from opencare.services.lab import LabService
from opencare.services.maternal import MaternalService
from opencare.services.opd import OpdService
from opencare.services.patients import PatientService
from opencare.services.pharmacy import PharmacyService
from opencare.services.procedures import ProcedureService
from opencare.services.radiology import RadiologyService
from opencare.services.reports import ReportService
from opencare.services.screening import ScreeningService
from opencare.services.stats import StatsService
from opencare.services.status import StatusService
from opencare.services.structures import StructureService
from opencare.services.surgery import SurgeryService
from opencare.services.users import UserAdminService
from opencare.services.vpn import VpnService
from opencare.services.ward import WardService

_bearer = HTTPBearer(
    auto_error=False,
    description="Access token JWT ottenuto da POST /auth/login",
)


def get_app_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_database(request: Request) -> Database:
    return request.app.state.db


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    database: Database = request.app.state.db
    async with database.session() as session:
        yield session


def get_admin_config_service(
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_app_settings),
) -> AdminConfigService:
    return AdminConfigService(session, settings)


def get_stats_service(
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_app_settings),
) -> StatsService:
    return StatsService(session, settings)


def get_auth_service(
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_app_settings),
) -> AuthService:
    return AuthService(session, settings)


def get_user_service(
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_app_settings),
) -> UserAdminService:
    return UserAdminService(session, settings)


def get_structure_service(
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_app_settings),
) -> StructureService:
    return StructureService(session, settings)


def get_patient_service(
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_app_settings),
) -> PatientService:
    return PatientService(session, settings)


def get_adt_service(
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_app_settings),
) -> AdtService:
    return AdtService(session, settings)


def get_ward_service(
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_app_settings),
) -> WardService:
    return WardService(session, settings)


def get_vpn_service(
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_app_settings),
) -> VpnService:
    return VpnService(session, settings)


def get_procedure_service(
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_app_settings),
) -> ProcedureService:
    return ProcedureService(session, settings)


def get_er_service(
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_app_settings),
) -> ErService:
    return ErService(session, settings)


def get_lab_service(
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_app_settings),
) -> LabService:
    return LabService(session, settings)


def get_radiology_service(
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_app_settings),
) -> RadiologyService:
    return RadiologyService(session, settings)


def get_pharmacy_service(
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_app_settings),
) -> PharmacyService:
    return PharmacyService(session, settings)


def get_billing_service(
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_app_settings),
) -> BillingService:
    return BillingService(session, settings)


def get_maternal_service(
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_app_settings),
) -> MaternalService:
    return MaternalService(session, settings)


def get_screening_service(
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_app_settings),
) -> ScreeningService:
    return ScreeningService(session, settings)


def get_surgery_service(
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_app_settings),
) -> SurgeryService:
    return SurgeryService(session, settings)


def get_opd_service(
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_app_settings),
) -> OpdService:
    return OpdService(session, settings)


def get_status_service(
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_app_settings),
) -> StatusService:
    return StatusService(session, settings)


def get_bureaucracy_service(
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_app_settings),
) -> BureaucracyService:
    return BureaucracyService(session, settings)


def get_document_service(
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_app_settings),
) -> DocumentService:
    return DocumentService(session, settings)


def get_report_service(
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_app_settings),
) -> ReportService:
    return ReportService(session, settings)


def get_btg_service(
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_app_settings),
) -> BreakGlassService:
    return BreakGlassService(session, settings)


async def get_authentication(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    service: AuthService = Depends(get_auth_service),
) -> Authentication:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AppError(401, "auth.missing_token")
    return await service.resolve_access_token(credentials.credentials)


def require_permission(code: str):
    async def _dependency(
        authentication: Authentication = Depends(get_authentication),
    ) -> Authentication:
        if not authentication.has(code):
            raise AppError(403, "auth.forbidden", {"permission": code})
        return authentication

    return _dependency


def client_info(request: Request) -> tuple[str | None, str | None]:
    ip = request.client.host if request.client else None
    return ip, request.headers.get("user-agent")


def request_id(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)
