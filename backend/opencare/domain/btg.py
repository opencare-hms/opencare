# SPDX-License-Identifier: AGPL-3.0-or-later
"""Regole del break-the-glass (accesso d'emergenza).

L'accesso eccezionale è ammesso solo con una motivazione sostanziale, per un
singolo paziente, per una finestra breve e con tracciamento integrale.
"""

from __future__ import annotations

from datetime import datetime

VALID_SCOPES = frozenset({"patient", "clinical"})
DEFAULT_SCOPE = "patient"


def reason_error(reason: str, min_length: int) -> str | None:
    if len((reason or "").strip()) < min_length:
        return "security.btg_reason_too_short"
    return None


def duration_error(duration_minutes: int, max_minutes: int) -> str | None:
    if duration_minutes < 1 or duration_minutes > max_minutes:
        return "security.btg_duration_invalid"
    return None


def scope_error(scope: str) -> str | None:
    if scope not in VALID_SCOPES:
        return "security.btg_scope_invalid"
    return None


def is_active(
    *, revoked_at: datetime | None, expires_at: datetime, now: datetime
) -> bool:
    return revoked_at is None and expires_at > now
