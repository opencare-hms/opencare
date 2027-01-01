# SPDX-License-Identifier: AGPL-3.0-or-later
"""Client REST per Orthanc (server DICOM).

Il server Orthanc di produzione ascolta solo su ``127.0.0.1:8042``: l'app gli
parla dal backend, così il browser non ha bisogno di raggiungere Orthanc.
Tutte le chiamate usano ``urllib`` in un thread separato per non bloccare il
event loop e sono protette da basic auth.
"""

from __future__ import annotations

import asyncio
import base64
import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from opencare.core.config import Settings
from opencare.core.errors import AppError


def format_patient_name(value: str | None) -> str:
    """Converte il nome DICOM ``COGNOME^NOME`` in ``COGNOME NOME``."""
    if not value:
        return ""
    parts = [part.strip() for part in value.replace("^", " ").split() if part.strip()]
    return " ".join(parts)


def dicom_date(value: str | None) -> str | None:
    """Da ``AAAAMMGG`` a ``AAAA-MM-GG``; ``None`` se non valida."""
    raw = (value or "").strip()
    if len(raw) < 8 or not raw[:8].isdigit():
        return None
    year, month, day = raw[:4], raw[4:6], raw[6:8]
    if year == "0000" or month == "00" or day == "00":
        return None
    return f"{year}-{month}-{day}"


def dicom_time(value: str | None) -> str | None:
    """Da ``HHMMSS`` (anche con frazioni) a ``HH:MM:SS``; ``None`` se non valida."""
    raw = (value or "").strip().split(".")[0]
    if len(raw) < 4 or not raw[:4].isdigit():
        return None
    hours, minutes = raw[:2], raw[2:4]
    seconds = raw[4:6] if len(raw) >= 6 and raw[4:6].isdigit() else "00"
    return f"{hours}:{minutes}:{seconds}"


def parse_study(payload: dict[str, Any]) -> dict[str, Any]:
    """Riduce la risposta ``/studies/{id}`` di Orthanc ai campi che servono."""
    main = payload.get("MainDicomTags") or {}
    patient = payload.get("PatientMainDicomTags") or {}
    series = payload.get("Series") or []
    modalities: list[str] = []
    instances = 0
    for item in series:
        tags = item.get("MainDicomTags") or {}
        modality = tags.get("Modality")
        if modality and modality not in modalities:
            modalities.append(modality)
        instances += len(item.get("Instances") or [])
    return {
        "orthanc_id": str(payload.get("ID") or ""),
        "study_instance_uid": main.get("StudyInstanceUID") or "",
        "patient_name": format_patient_name(patient.get("PatientName")),
        "patient_id": patient.get("PatientID") or "",
        "birth_date": dicom_date(patient.get("PatientBirthDate")),
        "study_date": dicom_date(main.get("StudyDate")),
        "study_time": dicom_time(main.get("StudyTime")),
        "description": main.get("StudyDescription") or "",
        "accession_number": main.get("AccessionNumber") or "",
        "modalities": modalities,
        "series_count": len(series),
        "instances_count": instances,
    }


class OrthancClient:
    def __init__(self, settings: Settings) -> None:
        self.base_url = (settings.orthanc_url or "").strip().rstrip("/")
        self.username = settings.orthanc_username
        self.password = settings.orthanc_password.get_secret_value()
        self.timeout = max(1, int(settings.orthanc_timeout_seconds))

    @property
    def configured(self) -> bool:
        return bool(self.base_url)

    def _require_config(self) -> None:
        if not self.configured:
            raise AppError(503, "radiology.orthanc_not_configured")

    def _fetch(self, path: str, *, accept: str = "application/json") -> bytes:
        token = base64.b64encode(
            f"{self.username}:{self.password}".encode("utf-8")
        ).decode("ascii")
        request = urllib.request.Request(f"{self.base_url}{path}", method="GET")
        request.add_header("Authorization", f"Basic {token}")
        request.add_header("Accept", accept)
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                return response.read()
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                raise AppError(404, "radiology.orthanc_study_not_found") from None
            raise AppError(
                503, "radiology.orthanc_unavailable", {"status": exc.code}
            ) from None
        except (urllib.error.URLError, TimeoutError, OSError):
            raise AppError(503, "radiology.orthanc_unavailable") from None

    async def _json(self, path: str) -> Any:
        self._require_config()
        raw = await asyncio.to_thread(self._fetch, path)
        try:
            return json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise AppError(503, "radiology.orthanc_unavailable") from None

    async def list_studies(self, *, limit: int = 200) -> list[dict[str, Any]]:
        ids = await self._json("/studies")
        if not isinstance(ids, list):
            return []
        studies: list[dict[str, Any]] = []
        for orthanc_id in ids[:limit]:
            try:
                payload = await self._json(
                    f"/studies/{urllib.parse.quote(str(orthanc_id), safe='')}"
                )
            except AppError as exc:
                if exc.code == "radiology.orthanc_study_not_found":
                    continue
                raise
            if isinstance(payload, dict):
                studies.append(parse_study(payload))
        return studies

    async def study(self, orthanc_id: str) -> dict[str, Any]:
        payload = await self._json(
            f"/studies/{urllib.parse.quote(orthanc_id, safe='')}"
        )
        if not isinstance(payload, dict):
            raise AppError(404, "radiology.orthanc_study_not_found")
        return parse_study(payload)

    async def preview(self, orthanc_id: str) -> bytes:
        self._require_config()
        return await asyncio.to_thread(
            self._fetch,
            f"/studies/{urllib.parse.quote(orthanc_id, safe='')}/preview",
            accept="image/png",
        )
