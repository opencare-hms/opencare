# SPDX-License-Identifier: AGPL-3.0-or-later
"""Configurazione applicativa (pydantic-settings).

Tutte le variabili d'ambiente hanno prefisso ``OPENCARE_``. La chiave maestra è
obbligatoria e deve essere base64 di 32 byte; non esiste un default insicuro.
"""

from __future__ import annotations

import base64
from functools import lru_cache
from typing import Literal

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

Environment = Literal["development", "test", "production"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="OPENCARE_",
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    environment: Environment = "development"

    # --- persistenza -----------------------------------------------------
    database_url: str = "sqlite+aiosqlite:///./data/opencare.db"

    # --- sicurezza -------------------------------------------------------
    master_key: SecretStr
    access_token_ttl_minutes: int = 15
    refresh_token_ttl_days: int = 7
    login_max_attempts: int = 5
    login_lockout_minutes: int = 5
    btg_reason_min_length: int = 30
    btg_max_duration_minutes: int = 60
    password_min_length: int = 12

    refresh_cookie_name: str = "opencare_refresh"
    csrf_cookie_name: str = "opencare_csrf"
    refresh_cookie_secure: bool = True

    # --- HTTP ------------------------------------------------------------
    allowed_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]
    docs_enabled: bool = True
    api_prefix: str = "/api/v1"

    # --- anagrafica ------------------------------------------------------
    patient_duplicate_score_threshold: int = 60
    patient_merge_undo_days: int = 7

    # --- documenti -------------------------------------------------------
    # Cartella degli artefatti PDF (referti firmati). Relativa alla cwd.
    artifact_dir: str = "./data/artifacts"
    # Validatore diverso dall'autore del referto (configurabile per presidio).
    report_require_distinct_validator: bool = True

    # --- degenza ---------------------------------------------------------
    # Finestra entro cui annullare una dimissione registrata per errore.
    adt_discharge_cancel_minutes: int = 30

    # --- radiologia: server DICOM Orthanc ---------------------------------
    # Vuoto = integrazione disattivata (la scheda Orthanc segnala che manca la
    # configurazione). In produzione: http://127.0.0.1:8042 sul server.
    orthanc_url: str = ""
    orthanc_username: str = "opencare"
    orthanc_password: SecretStr = SecretStr("")
    orthanc_timeout_seconds: int = 8

    # --- portale VPN (pagina pubblica /vpn) ------------------------------
    # Cartella dei file .conf dei dispositivi WireGuard pubblicati per il
    # portale: deploy/wg-add-client.sh copia qui <nome utente>.conf.
    vpn_client_dir: str = "/opt/opencare/data/vpn-clients"

    # --- struttura -------------------------------------------------------
    organization_name: str = "Ospedale Umberto I di Siracusa"
    organization_legal_name: str = "Azienda Sanitaria Provinciale di Siracusa"
    timezone: str = "Europe/Rome"
    default_locale: str = "it"

    @field_validator("master_key")
    @classmethod
    def _validate_master_key(cls, value: SecretStr) -> SecretStr:
        raw = value.get_secret_value().strip()
        try:
            decoded = base64.b64decode(raw, validate=True)
        except Exception as exc:  # binascii.Error, ValueError
            raise ValueError(
                "OPENCARE_MASTER_KEY deve essere base64 di 32 byte "
                "(generare con: python -m opencare.cli gen-key)"
            ) from exc
        if len(decoded) != 32:
            raise ValueError(
                "OPENCARE_MASTER_KEY deve decodificare esattamente 32 byte "
                f"(trovati {len(decoded)})"
            )
        return SecretStr(raw)

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def cookie_secure(self) -> bool:
        """In produzione i cookie sono sempre Secure, qualunque sia la config."""
        return True if self.is_production else self.refresh_cookie_secure

    @property
    def api_docs_enabled(self) -> bool:
        return self.docs_enabled and not self.is_production

    @property
    def refresh_cookie_path(self) -> str:
        return f"{self.api_prefix}/auth"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


def clear_settings_cache() -> None:
    get_settings.cache_clear()
