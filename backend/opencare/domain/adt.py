# SPDX-License-Identifier: AGPL-3.0-or-later
"""Regole pure di degenza e osservazione (nessun I/O).

- NEWS2 calcolato dai parametri vitali, con punteggio per parametro e allerta
  clinica (≥ 5 oppure un singolo parametro a 3);
- intervalli fisiologici ammessi, condivisi tra API e test;
- giorni di degenza per differenza di date di calendario;
- transizioni ammesse di ricovero e regole di assegnazione del letto.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from opencare.core.errors import AppError

ADMISSION_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "PLANNED": ("ACTIVE", "CANCELLED"),
    "ACTIVE": ("DISCHARGED", "DECEASED"),
    "DISCHARGED": (),
    "DECEASED": (),
    "CANCELLED": (),
}

ENCOUNTER_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "OPEN": ("CLOSED", "CANCELLED"),
    "CLOSED": (),
    "CANCELLED": (),
}

# Limiti "hard" dei parametri vitali (la UI avvisa prima, il database rifiuta).
VITAL_RANGES: dict[str, tuple[float, float]] = {
    "respiratory_rate": (4, 60),
    "spo2": (50, 100),
    "systolic_bp": (40, 300),
    "diastolic_bp": (20, 200),
    "pulse": (20, 250),
    "temperature": (30.0, 45.0),
    "pain_nrs": (0, 10),
    "glucose": (10, 900),
    "gcs_total": (3, 15),
}


@dataclass(frozen=True)
class News2Result:
    score: int
    is_abnormal: bool
    components: dict[str, int]


def _score_respiration(value: float) -> int:
    if value <= 8:
        return 3
    if value <= 11:
        return 1
    if value <= 20:
        return 0
    if value <= 24:
        return 2
    return 3


def _score_spo2(value: float) -> int:
    if value <= 91:
        return 3
    if value <= 93:
        return 2
    if value <= 95:
        return 1
    return 0


def _score_systolic(value: float) -> int:
    if value <= 90:
        return 3
    if value <= 100:
        return 2
    if value <= 110:
        return 1
    if value <= 219:
        return 0
    return 3


def _score_pulse(value: float) -> int:
    if value <= 40:
        return 3
    if value <= 50:
        return 1
    if value <= 90:
        return 0
    if value <= 110:
        return 1
    if value <= 130:
        return 2
    return 3


def _score_temperature(value: float) -> int:
    if value <= 35.0:
        return 3
    if value <= 36.0:
        return 1
    if value <= 38.0:
        return 0
    if value <= 39.0:
        return 1
    return 2


def compute_news2(values: Mapping[str, Any]) -> News2Result:
    """NEWS2 dai parametri disponibili; i parametri assenti valgono 0.

    ``consciousness`` è ``A`` (alert) oppure ``C``/``V``/``P``/``U``.
    """
    components: dict[str, int] = {}
    if values.get("respiratory_rate") is not None:
        components["respiratory_rate"] = _score_respiration(
            float(values["respiratory_rate"])
        )
    if values.get("spo2") is not None:
        components["spo2"] = _score_spo2(float(values["spo2"]))
    if values.get("on_oxygen"):
        components["oxygen"] = 2
    if values.get("systolic_bp") is not None:
        components["systolic_bp"] = _score_systolic(float(values["systolic_bp"]))
    if values.get("pulse") is not None:
        components["pulse"] = _score_pulse(float(values["pulse"]))
    consciousness = str(values.get("consciousness") or "A").upper()
    if consciousness != "A":
        components["consciousness"] = 3
    if values.get("temperature") is not None:
        components["temperature"] = _score_temperature(float(values["temperature"]))

    score = sum(components.values())
    is_abnormal = score >= 5 or any(component == 3 for component in components.values())
    return News2Result(score=score, is_abnormal=is_abnormal, components=components)


def validate_vitals(values: Mapping[str, Any]) -> dict[str, Any]:
    """Normalizza e verifica i parametri vitali; solleva 422 sui valori fuori range."""
    normalized: dict[str, Any] = {}
    for key, raw in values.items():
        if raw is None or raw == "":
            continue
        if key not in VITAL_RANGES and key not in ("on_oxygen", "consciousness"):
            # Campi accessori (es. note) non entrano nei parametri strutturati.
            continue
        if key in ("on_oxygen",):
            normalized[key] = bool(raw)
            continue
        if key == "consciousness":
            consciousness = str(raw).upper()
            if consciousness not in ("A", "C", "V", "P", "U"):
                raise AppError(422, "adt.observation_value_invalid", {"field": key})
            normalized[key] = consciousness
            continue
        try:
            value = float(raw)
        except (TypeError, ValueError) as exc:
            raise AppError(
                422, "adt.observation_value_invalid", {"field": key}
            ) from exc
        bounds = VITAL_RANGES.get(key)
        if bounds is not None and not bounds[0] <= value <= bounds[1]:
            raise AppError(
                422,
                "adt.observation_value_out_of_range",
                {"field": key, "min": bounds[0], "max": bounds[1]},
            )
        normalized[key] = int(value) if value.is_integer() else value
    return normalized


def length_of_stay(admitted_at: datetime, discharged_at: datetime) -> int:
    """Giorni di degenza per differenza di date di calendario (mai negativi)."""
    return max((discharged_at.date() - admitted_at.date()).days, 0)


def check_admission_transition(current: str, target: str) -> None:
    allowed = ADMISSION_TRANSITIONS.get(current, ())
    if target not in allowed:
        raise AppError(
            409,
            "adt.transition_invalid",
            {"from": current, "to": target},
        )


def admission_state(*, admitted_at: datetime | None, discharged_at: datetime | None) -> str:
    """Stato derivato del ricovero (la tabella non ha una colonna di stato)."""
    if admitted_at is None:
        return "PLANNED"
    if discharged_at is None:
        return "ACTIVE"
    return "DISCHARGED"


def bed_must_be_free(status: str) -> None:
    if status == "OCCUPIED":
        raise AppError(409, "adt.bed_occupied")
    if status == "BLOCKED":
        raise AppError(409, "adt.bed_blocked")


def discharge_requires_diagnosis(outcome: str) -> bool:
    """La diagnosi di dimissione è obbligatoria tranne per decesso e trasferimento."""
    return outcome in ("HOME", "VOLUNTARY")


def sdo_status_for(outcome: str) -> str:
    """La SDO nasce come bozza; il decesso non genera flusso SDO."""
    return "EXCLUDED" if outcome == "DECEASED" else "DRAFT"


def validate_discharge(*, outcome: str, icd10: str | None) -> None:
    if outcome not in ("HOME", "TRANSFER", "DECEASED", "VOLUNTARY", "AGAINST_ADVICE"):
        raise AppError(422, "adt.discharge_outcome_invalid", {"outcome": outcome})
    if discharge_requires_diagnosis(outcome) and not (icd10 or "").strip():
        raise AppError(422, "adt.discharge_diagnosis_required", {"outcome": outcome})


def bed_occupancy_available(*, status: str, has_open_assignment: bool) -> tuple[bool, str | None]:
    if has_open_assignment or status == "OCCUPIED":
        return False, "adt.bed_occupied"
    if status == "BLOCKED":
        return False, "adt.bed_blocked"
    return True, None


def normalize_coding_system(value: str) -> str:
    normalized = value.strip().upper().replace("-", "").replace("_", "")
    if normalized in ("ICD10", "ICD10CM"):
        return "ICD10"
    if normalized in ("ICD9CM", "ICD9"):
        return "ICD9CM"
    raise AppError(422, "adt.coding_system_invalid", {"coding_system": value})


def parse_datetime(value: Any, field: str = "value") -> datetime:
    if isinstance(value, datetime):
        return value.replace(tzinfo=None)
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).replace(tzinfo=None)
    except (TypeError, ValueError) as exc:
        raise AppError(422, "adt.datetime_invalid", {"field": field}) from exc


def parse_date(value: Any) -> date | None:
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value))
    except ValueError as exc:
        raise AppError(422, "adt.date_invalid", {"value": str(value)}) from exc
