# SPDX-License-Identifier: AGPL-3.0-or-later
"""Portale VPN: accesso con nome utente e password, download del proprio .conf.

Il portale è pubblico (nginx espone ``/vpn`` e ``/api/v1/vpn/``) ma i file di
configurazione dei dispositivi arrivano da una cartella leggibile dal servizio
``opencare``: ``deploy/wg-add-client.sh`` copia lì ogni ``<utente>.conf``.
Il nome del dispositivo è il nome utente OpenCare.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import qrcode
import qrcode.image.svg
from sqlalchemy.ext.asyncio import AsyncSession

from opencare.core.config import Settings
from opencare.core.errors import AppError
from opencare.core.security import is_valid_username, normalize_username
from opencare.domain.actor import Actor
from opencare.repositories.users import UserRepository
from opencare.services.audit import AuditService
from opencare.services.auth import Authentication, AuthService, IssuedSession


class VpnService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self.session = session
        self.settings = settings
        self.users = UserRepository(session)
        self.auth = AuthService(session, settings)
        self.audit = AuditService(session)

    async def login(
        self,
        *,
        username: str,
        password: str,
        ip: str | None = None,
        user_agent: str | None = None,
        request_id: str | None = None,
    ) -> IssuedSession:
        """Login con soli nome utente e password (senza codice struttura).

        Cerca l'utente in tutte le strutture: se il nome è univoco delega al
        login normale, così valgono blocco tentativi, audit e sessione.
        """
        normalized = normalize_username(username)
        if not is_valid_username(normalized):
            raise AppError(401, "auth.invalid_credentials")
        matches = await self.users.find_by_username(normalized)
        if len(matches) != 1:
            raise AppError(401, "auth.invalid_credentials")
        user = matches[0]
        return await self.auth.login(
            structure_code=user.organization.code,
            username=normalized,
            password=password,
            ip=ip,
            user_agent=user_agent,
            request_id=request_id,
        )

    async def config(self, authentication: Authentication) -> dict[str, Any]:
        username = normalize_username(authentication.user.username)
        if not is_valid_username(username):
            raise AppError(422, "vpn.device_name_invalid")
        path = Path(self.settings.vpn_client_dir) / f"{username}.conf"
        try:
            if not path.is_file():
                raise FileNotFoundError
            text = path.read_text(encoding="utf-8")
        except (FileNotFoundError, OSError):
            raise AppError(
                404, "vpn.device_not_found", {"username": username}
            ) from None
        if "[Interface]" not in text or "PrivateKey" not in text:
            raise AppError(422, "vpn.device_config_invalid")

        qr = qrcode.make(text, image_factory=qrcode.image.svg.SvgPathImage, box_size=10)
        svg = qr.to_string()
        if isinstance(svg, bytes):
            svg = svg.decode("utf-8")

        await self.audit.record(
            action="vpn.config.viewed",
            entity="user",
            entity_id=authentication.user.id,
            actor=Actor(
                user_id=authentication.user.id,
                role=authentication.primary_role,
            ),
            reason=f"device={username}",
        )
        await self.session.commit()
        return {
            "device": username,
            "filename": f"{username}.conf",
            "config": text,
            "qr_svg": svg,
        }
