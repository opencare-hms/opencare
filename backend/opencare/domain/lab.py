# SPDX-License-Identifier: AGPL-3.0-or-later
"""Regole pure del laboratorio: intervalli di riferimento e flag.

Il flag viene calcolato al momento dell'inserimento e fotografato insieme
all'intervallo usato, così un cambio futuro dei range non riscrive la storia.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from datetime import date
from decimal import Decimal
from typing import Any


def age_on(birth_date: date | None, on: date) -> int | None:
    if birth_date is None:
        return None
    return on.year - birth_date.year - ((on.month, on.day) < (birth_date.month, birth_date.day))


def select_range(
    ranges: Iterable[Any], *, sex: str | None, age: int | None
) -> Any | None:
    """Sceglie l'intervallo più specifico (sesso e fascia d'età)."""
    best = None
    best_score = -1
    for item in ranges:
        item_sex = getattr(item, "sex", None)
        if item_sex and sex and item_sex != sex:
            continue
        age_min = getattr(item, "age_min", None)
        age_max = getattr(item, "age_max", None)
        if age is not None:
            if age_min is not None and age < age_min:
                continue
            if age_max is not None and age > age_max:
                continue
        score = (1 if item_sex else 0) + (1 if age_min is not None or age_max is not None else 0)
        if score > best_score:
            best = item
            best_score = score
    return best


def to_decimal(value: Any) -> Decimal | None:
    if value is None or value == "":
        return None
    if isinstance(value, Decimal):
        return value
    try:
        return Decimal(str(value))
    except (ArithmeticError, ValueError):
        return None


def compute_flag(
    value: Decimal | None,
    *,
    low: Decimal | None,
    high: Decimal | None,
    critical_low: Decimal | None,
    critical_high: Decimal | None,
) -> str:
    if value is None:
        return "NORMAL"
    if critical_low is not None and value < critical_low:
        return "CRITICAL_LOW"
    if critical_high is not None and value > critical_high:
        return "CRITICAL_HIGH"
    if low is not None and value < low:
        return "LOW"
    if high is not None and value > high:
        return "HIGH"
    return "NORMAL"


def range_snapshot(item: Any | None, *, sex: str | None, age: int | None) -> dict[str, Any]:
    if item is None:
        return {"sex": sex, "age": age}
    return {
        "sex": getattr(item, "sex", None),
        "age_min": getattr(item, "age_min", None),
        "age_max": getattr(item, "age_max", None),
        "low": str(getattr(item, "low", "") or ""),
        "high": str(getattr(item, "high", "") or ""),
        "critical_low": str(getattr(item, "critical_low", "") or ""),
        "critical_high": str(getattr(item, "critical_high", "") or ""),
        "unit": getattr(item, "unit", None),
        "age_at_result": age,
    }


def is_critical(flag: str) -> bool:
    return flag in ("CRITICAL_LOW", "CRITICAL_HIGH")


def summarize_flags(flags: Mapping[str, str]) -> list[str]:
    return sorted(code for code, flag in flags.items() if flag not in ("NORMAL",))
