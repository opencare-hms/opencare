# SPDX-License-Identifier: AGPL-3.0-or-later
"""Regole pure ADT: NEWS2, intervalli, degenza, transizioni, letti."""

from __future__ import annotations

from datetime import date, datetime

import pytest

from opencare.core.errors import AppError
from opencare.domain.adt import (
    admission_state,
    bed_must_be_free,
    bed_occupancy_available,
    check_admission_transition,
    compute_news2,
    length_of_stay,
    normalize_coding_system,
    parse_date,
    parse_datetime,
    sdo_status_for,
    validate_discharge,
    validate_vitals,
)

NORMAL = {
    "respiratory_rate": 16,
    "spo2": 98,
    "systolic_bp": 120,
    "pulse": 72,
    "temperature": 36.6,
    "consciousness": "A",
}


def test_news2_normal_is_zero_and_not_abnormal() -> None:
    result = compute_news2(NORMAL)
    assert result.score == 0
    assert result.is_abnormal is False
    assert result.components == {
        "respiratory_rate": 0,
        "spo2": 0,
        "systolic_bp": 0,
        "pulse": 0,
        "temperature": 0,
    }


def test_news2_single_red_parameter_marks_abnormal() -> None:
    result = compute_news2({**NORMAL, "spo2": 90})
    assert result.components["spo2"] == 3
    assert result.score == 3
    assert result.is_abnormal is True


def test_news2_oxygen_and_consciousness_add_points() -> None:
    result = compute_news2({**NORMAL, "on_oxygen": True, "consciousness": "V"})
    assert result.score == 5
    assert result.is_abnormal is True


def test_validate_vitals_rejects_out_of_range_and_unknown_consciousness() -> None:
    with pytest.raises(AppError) as out_of_range:
        validate_vitals({"pulse": 400})
    assert out_of_range.value.status_code == 422
    assert out_of_range.value.code == "adt.observation_value_out_of_range"

    with pytest.raises(AppError) as invalid:
        validate_vitals({"consciousness": "Z"})
    assert invalid.value.code == "adt.observation_value_invalid"


def test_validate_vitals_normalizes_numbers_and_drops_accessories() -> None:
    values = validate_vitals(
        {"temperature": "38.2", "pulse": 88.0, "on_oxygen": 1, "note": "a letto"}
    )
    assert values == {"temperature": 38.2, "pulse": 88, "on_oxygen": True}


def test_length_of_stay_uses_calendar_days() -> None:
    admitted = datetime(2026, 3, 1, 23, 30)
    discharged = datetime(2026, 3, 3, 6, 0)
    assert length_of_stay(admitted, discharged) == 2
    assert length_of_stay(discharged, admitted) == 0


def test_admission_state_and_transitions() -> None:
    now = datetime(2026, 3, 1, 10, 0)
    assert admission_state(admitted_at=None, discharged_at=None) == "PLANNED"
    assert admission_state(admitted_at=now, discharged_at=None) == "ACTIVE"
    assert admission_state(admitted_at=now, discharged_at=now) == "DISCHARGED"

    check_admission_transition("ACTIVE", "DISCHARGED")
    check_admission_transition("ACTIVE", "DECEASED")
    with pytest.raises(AppError) as exc:
        check_admission_transition("DISCHARGED", "ACTIVE")
    assert exc.value.status_code == 409


def test_bed_rules() -> None:
    bed_must_be_free("FREE")
    with pytest.raises(AppError) as occupied:
        bed_must_be_free("OCCUPIED")
    assert occupied.value.code == "adt.bed_occupied"
    with pytest.raises(AppError) as blocked:
        bed_must_be_free("BLOCKED")
    assert blocked.value.code == "adt.bed_blocked"

    assert bed_occupancy_available(status="FREE", has_open_assignment=False) == (True, None)
    available, reason = bed_occupancy_available(status="FREE", has_open_assignment=True)
    assert available is False and reason == "adt.bed_occupied"


def test_discharge_rules() -> None:
    validate_discharge(outcome="HOME", icd10="I10")
    validate_discharge(outcome="DECEASED", icd10=None)
    with pytest.raises(AppError) as missing:
        validate_discharge(outcome="HOME", icd10="  ")
    assert missing.value.code == "adt.discharge_diagnosis_required"
    with pytest.raises(AppError) as invalid:
        validate_discharge(outcome="HOLIDAY", icd10="I10")
    assert invalid.value.code == "adt.discharge_outcome_invalid"

    assert sdo_status_for("HOME") == "DRAFT"
    assert sdo_status_for("DECEASED") == "EXCLUDED"


def test_coding_and_date_parsing() -> None:
    assert normalize_coding_system("icd-10") == "ICD10"
    assert normalize_coding_system("ICD_9_CM") == "ICD9CM"
    with pytest.raises(AppError):
        normalize_coding_system("SNOMED")

    assert parse_datetime("2026-03-01T10:00:00Z") == datetime(2026, 3, 1, 10, 0)
    assert parse_date("2026-03-01") == date(2026, 3, 1)
    assert parse_date(None) is None
