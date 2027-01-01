# SPDX-License-Identifier: AGPL-3.0-or-later
"""Regole pure della refertazione.

- transizioni di versione/report di docs/03 §5;
- hash canonico del contenuto (SHA-256 su JSON ordinato UTF-8), usato da firma,
  PDF e verifica;
- requisiti minimi per l'invio in validazione e per le rettifiche.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from typing import Any

from opencare.core.errors import AppError
from opencare.domain import enums

REPORT_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "DRAFT": ("IN_VALIDATION", "CANCELLED"),
    "IN_VALIDATION": ("DRAFT", "VALIDATED", "CANCELLED"),
    "VALIDATED": ("SIGNED", "CANCELLED"),
    "SIGNED": ("RECTIFIED",),
    "RECTIFIED": ("RECTIFIED",),
    "CANCELLED": (),
}

IMMUTABLE_STATUSES = frozenset({"SIGNED", "RECTIFIED", "CANCELLED"})


def check_report_transition(current: str, target: str) -> None:
    if target not in REPORT_TRANSITIONS.get(current, ()):
        raise AppError(
            409, "report.transition_invalid", {"from": current, "to": target}
        )


def canonical_payload(
    *,
    content: Mapping[str, Any] | None,
    plain_text: str | None,
    diagnosis: str | None,
    icd10_code: str | None,
) -> dict[str, Any]:
    return {
        "content": content or {},
        "plain_text": plain_text or "",
        "diagnosis": diagnosis or "",
        "icd10_code": icd10_code or "",
    }


def compute_body_hash(
    *,
    content: Mapping[str, Any] | None,
    plain_text: str | None,
    diagnosis: str | None,
    icd10_code: str | None,
) -> str:
    payload = canonical_payload(
        content=content, plain_text=plain_text, diagnosis=diagnosis, icd10_code=icd10_code
    )
    encoded = json.dumps(
        payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def validate_submit(*, content: Mapping[str, Any] | None, plain_text: str | None) -> None:
    if len((plain_text or "").strip()) < 10 and not (content or {}):
        raise AppError(422, "report.content_required", {"min_length": 10})


def require_reason(reason: str | None, *, minimum: int) -> str:
    cleaned = (reason or "").strip()
    if len(cleaned) < minimum:
        raise AppError(
            422, "report.reason_required", {"min_length": minimum}
        )
    return cleaned


def validate_for_signature(
    *, status: str, signature_method: str, body_hash: str, artifact_hash: str | None
) -> None:
    if status != "VALIDATED":
        raise AppError(409, "report.not_validated", {"status": status})
    if signature_method not in enums.SIGNATURE_METHODS:
        raise AppError(
            422, "report.signature_method_invalid", {"method": signature_method}
        )
    if signature_method != "SIMPLE":
        # OTP/FEA richiedono un provider esterno: nessuna firma simulata.
        raise AppError(
            422,
            "report.signature_method_unavailable",
            {"method": signature_method, "available": ["SIMPLE"]},
        )
    if artifact_hash is not None and artifact_hash != body_hash:
        raise AppError(409, "report.artifact_hash_mismatch")


def sections_from_content(content: Mapping[str, Any] | None) -> list[tuple[str, str]]:
    from opencare.domain.clinical_extras import extras_sections

    sections: list[tuple[str, str]] = []
    raw = (content or {}).get("sections")
    if isinstance(raw, list):
        for item in raw:
            if not isinstance(item, Mapping):
                continue
            title = str(item.get("title") or "").strip()
            text = str(item.get("text") or "").strip()
            if title or text:
                sections.append((title, text))
    sections.extend(extras_sections(content))
    return sections


def validate_addendum(*, current_status: str, reason: str | None) -> str:
    if current_status not in ("SIGNED", "RECTIFIED"):
        raise AppError(409, "report.addendum_not_allowed", {"status": current_status})
    return require_reason(reason, minimum=20)
