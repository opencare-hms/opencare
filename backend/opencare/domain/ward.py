# SPDX-License-Identifier: AGPL-3.0-or-later
"""Regole pure della degenza: score SOFA, orari della terapia, bilancio idrico."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from opencare.core.errors import AppError

DEFAULT_THERAPY_TIMES: tuple[str, ...] = (
    "06:00", "08:00", "12:00", "14:00", "18:00", "20:00", "22:00"
)


@dataclass(frozen=True)
class SofaResult:
    total: int
    components: dict[str, int]


def _score_respiration(pao2_fio2: float) -> int:
    if pao2_fio2 < 100:
        return 4
    if pao2_fio2 < 200:
        return 3
    if pao2_fio2 < 300:
        return 2
    if pao2_fio2 < 400:
        return 1
    return 0


def _score_coagulation(platelets: float) -> int:
    if platelets < 20:
        return 4
    if platelets < 50:
        return 3
    if platelets < 100:
        return 2
    if platelets < 150:
        return 1
    return 0


def _score_liver(bilirubin: float) -> int:
    if bilirubin >= 12.0:
        return 4
    if bilirubin >= 6.0:
        return 3
    if bilirubin >= 2.0:
        return 2
    if bilirubin >= 1.2:
        return 1
    return 0


def _score_cardiovascular(map_value: float, vasopressors: str) -> int:
    vaso = (vasopressors or "NONE").upper()
    if vaso in ("HIGH", "DOPAMINE_HIGH", "EPINEPHRINE", "NOREPINEPHRINE"):
        return 4
    if vaso in ("MEDIUM", "DOPAMINE_MEDIUM"):
        return 3
    if vaso in ("LOW", "DOBUTAMINE"):
        return 2
    if map_value < 70:
        return 1
    return 0


def _score_cns(gcs: float) -> int:
    if gcs < 6:
        return 4
    if gcs < 10:
        return 3
    if gcs < 13:
        return 2
    if gcs < 15:
        return 1
    return 0


def _score_renal(creatinine: float, urine_ml: float | None) -> int:
    score = 0
    if creatinine >= 5.0:
        score = 4
    elif creatinine >= 3.5:
        score = 3
    elif creatinine >= 2.0:
        score = 2
    elif creatinine >= 1.2:
        score = 1
    if urine_ml is not None:
        if urine_ml < 200:
            score = max(score, 4)
        elif urine_ml < 500:
            score = max(score, 3)
    return score


def compute_sofa(inputs: Mapping[str, Any]) -> SofaResult:
    """SOFA dai valori inseriti: PaO2/FiO2, piastrine, bilirubina, MAP, GCS, creatinina."""
    required = ("pao2_fio2", "platelets", "bilirubin", "map", "gcs", "creatinine")
    missing = [key for key in required if inputs.get(key) in (None, "")]
    if missing:
        raise AppError(422, "ward.sofa_inputs_required", {"fields": missing})
    components = {
        "respiration": _score_respiration(float(inputs["pao2_fio2"])),
        "coagulation": _score_coagulation(float(inputs["platelets"])),
        "liver": _score_liver(float(inputs["bilirubin"])),
        "cardiovascular": _score_cardiovascular(
            float(inputs["map"]), str(inputs.get("vasopressors") or "NONE")
        ),
        "cns": _score_cns(float(inputs["gcs"])),
        "renal": _score_renal(
            float(inputs["creatinine"]),
            float(inputs["urine_output_ml"])
            if inputs.get("urine_output_ml") not in (None, "")
            else None,
        ),
    }
    return SofaResult(total=sum(components.values()), components=components)


def normalize_times(raw: Any) -> list[str]:
    """Estrae orari HH:MM validi da una lista o da testo separato da virgole."""
    if raw is None:
        return list(DEFAULT_THERAPY_TIMES)
    items = raw if isinstance(raw, (list, tuple)) else str(raw).split(",")
    result: list[str] = []
    for item in items:
        text = str(item).strip()
        if not text:
            continue
        parts = text.split(":")
        if len(parts) != 2 or not all(part.isdigit() for part in parts):
            raise AppError(422, "ward.time_invalid", {"value": text})
        hour, minute = int(parts[0]), int(parts[1])
        if not (0 <= hour <= 23 and 0 <= minute <= 59):
            raise AppError(422, "ward.time_invalid", {"value": text})
        value = f"{hour:02d}:{minute:02d}"
        if value not in result:
            result.append(value)
    if not result:
        raise AppError(422, "ward.time_invalid", {"value": str(raw)})
    return sorted(result)


def fluid_totals(entries: list[Any]) -> dict[str, int]:
    intake = sum(
        (
            getattr(row, "intake_oral_ml", 0)
            + getattr(row, "intake_iv_ml", 0)
            + getattr(row, "intake_other_ml", 0)
        )
        for row in entries
    )
    output = sum(
        (
            getattr(row, "output_urine_ml", 0)
            + getattr(row, "output_drain_ml", 0)
            + getattr(row, "output_other_ml", 0)
        )
        for row in entries
    )
    return {"intake_ml": intake, "output_ml": output, "balance_ml": intake - output}


__all__ = ["DEFAULT_THERAPY_TIMES", "SofaResult", "compute_sofa", "fluid_totals", "normalize_times"]
