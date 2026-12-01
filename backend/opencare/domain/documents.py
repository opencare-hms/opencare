# SPDX-License-Identifier: AGPL-3.0-or-later
"""Regole pure dei documenti clinici (docs/03 §6.3).

``DRAFT → ISSUED → SIGNED → RECTIFIED`` con ``CANCELLED`` ammesso solo prima
della firma. L'emissione assegna il protocollo e congela il contenuto; una
rettifica crea una nuova versione immutabile senza toccare quella firmata.
"""

from __future__ import annotations

import base64
import binascii
import hashlib

from opencare.core.errors import AppError
from opencare.domain import enums

DOCUMENT_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "DRAFT": ("ISSUED", "CANCELLED"),
    "ISSUED": ("SIGNED", "CANCELLED"),
    "SIGNED": ("RECTIFIED",),
    "RECTIFIED": (),
    "CANCELLED": (),
}

IMMUTABLE_STATUSES = frozenset({"ISSUED", "SIGNED", "RECTIFIED", "CANCELLED"})

MAX_CAPTURE_BYTES = 512 * 1024
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def check_document_transition(current: str, target: str) -> None:
    if target not in DOCUMENT_TRANSITIONS.get(current, ()):
        raise AppError(
            409, "document.transition_invalid", {"from": current, "to": target}
        )


def compute_document_hash(html: str) -> str:
    return hashlib.sha256(html.encode("utf-8")).hexdigest()


def require_reason(reason: str | None, *, minimum: int) -> str:
    cleaned = (reason or "").strip()
    if len(cleaned) < minimum:
        raise AppError(422, "document.reason_required", {"min_length": minimum})
    return cleaned


def validate_signature(
    *,
    status: str,
    signature_method: str,
    body_hash: str,
    content_hash: str,
) -> None:
    if status != "ISSUED":
        raise AppError(409, "document.not_issued", {"status": status})
    method = signature_method.upper()
    if method not in enums.SIGNATURE_METHODS:
        raise AppError(422, "document.signature_method_invalid", {"method": method})
    if method != "SIMPLE":
        raise AppError(
            422,
            "document.signature_method_unavailable",
            {"method": method, "available": ["SIMPLE"]},
        )
    # Il PDF archiviato è una resa del corpo: il confronto utile è fra
    # l'hash registrato e quello ricalcolato dal contenuto conservato, così
    # una manomissione del testo viene intercettata prima della firma.
    if content_hash != body_hash:
        raise AppError(409, "document.artifact_hash_mismatch")


def decode_capture(image_base64: str) -> bytes:
    raw = (image_base64 or "").strip()
    if raw.startswith("data:"):
        raw = raw.split(",", 1)[-1]
    try:
        data = base64.b64decode(raw, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise AppError(422, "document.capture_invalid_base64") from exc
    if not data.startswith(PNG_SIGNATURE):
        raise AppError(422, "document.capture_not_png")
    if len(data) > MAX_CAPTURE_BYTES:
        raise AppError(422, "document.capture_too_large", {"max_bytes": MAX_CAPTURE_BYTES})
    return data


def format_protocol(year: int, number: int) -> str:
    return f"DOC-{year}-{number:06d}"
