# SPDX-License-Identifier: AGPL-3.0-or-later
"""Gestione del tempo.

Convenzione del progetto: nei database SQLite i timestamp sono **datetime naive
in UTC** (SQLite non conserva l'offset). L'esposizione API aggiunge la `Z`.
"""

from __future__ import annotations

from datetime import UTC, datetime


def utcnow() -> datetime:
    """Adesso, naive, in UTC (formato di persistenza)."""
    return datetime.now(UTC).replace(tzinfo=None)


def iso_z(value: datetime) -> str:
    """Serializza un datetime naive-UTC come ISO 8601 con suffisso Z."""
    if value.tzinfo is not None:
        value = value.astimezone(UTC).replace(tzinfo=None)
    return value.isoformat(timespec="milliseconds") + "Z"


def naive_utc(value: datetime) -> datetime:
    """Normalizza un datetime (aware o naive) a naive-UTC."""
    if value.tzinfo is None:
        return value
    return value.astimezone(UTC).replace(tzinfo=None)
