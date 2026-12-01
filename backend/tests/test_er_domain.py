# SPDX-License-Identifier: AGPL-3.0-or-later
"""Regole pure del Pronto Soccorso: transizioni, triage, chiusure, sovraffollamento."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from opencare.core.errors import AppError
from opencare.domain.er import (
    TriageRuleSpec,
    check_er_transition,
    closure_state,
    is_overdue,
    is_terminal,
    minutes_between,
    overcrowding_level,
    suggest_code,
    ticket_due_for,
    validate_closure,
    validate_triage_assignment,
)

ALL = {
    "er.access.read",
    "er.access.update",
    "er.triage.create",
    "er.clinical.record",
    "er.access.close",
    "adt.admission.create",
    "er.state.rectify",
}

RULES = (
    TriageRuleSpec(
        name="news2_critico",
        priority=1,
        output_code="RED",
        score=50,
        explanation_key="r.news2",
        conditions=({"field": "news2", "op": "gte", "value": 7},),
    ),
    TriageRuleSpec(
        name="ipoossia",
        priority=3,
        output_code="ORANGE",
        score=30,
        explanation_key="r.spo2",
        conditions=({"field": "spo2", "op": "lt", "value": 90},),
    ),
    TriageRuleSpec(
        name="trauma",
        priority=2,
        output_code="RED",
        score=40,
        explanation_key="r.trauma",
        conditions=({"field": "trauma", "op": "eq", "value": True},),
    ),
)


def test_er_transitions_and_terminal_states() -> None:
    check_er_transition("REGISTERED", "WAITING_TRIAGE", permissions=ALL)
    check_er_transition("TRIAGED", "IN_VISIT", permissions=ALL)
    check_er_transition("WAITING_ADMISSION", "ADMITTED", permissions=ALL)

    with pytest.raises(AppError) as invalid:
        check_er_transition("REGISTERED", "IN_VISIT", permissions=ALL)
    assert invalid.value.code == "er.transition_invalid"

    with pytest.raises(AppError) as forbidden:
        check_er_transition("TRIAGED", "IN_VISIT", permissions={"er.access.read"})
    assert forbidden.value.status_code == 403

    assert is_terminal("DISCHARGED") is True
    assert is_terminal("IN_VISIT") is False


def test_rectification_requires_permission_and_long_reason() -> None:
    with pytest.raises(AppError) as short:
        check_er_transition(
            "DECEASED", "IN_TREATMENT", permissions=ALL, reason="troppo corto"
        )
    assert short.value.code == "er.rectify_reason_too_short"

    with pytest.raises(AppError) as forbidden:
        check_er_transition(
            "LEFT_BEFORE_VISIT",
            "WAITING_TRIAGE",
            permissions=ALL - {"er.state.rectify"},
            reason="Rientro documentato dal paziente",
        )
    assert forbidden.value.status_code == 403

    check_er_transition(
        "LEFT_BEFORE_VISIT",
        "WAITING_TRIAGE",
        permissions=ALL,
        reason="Rientro documentato dal paziente",
    )


def test_triage_suggestion_picks_highest_priority_match() -> None:
    suggestion = suggest_code(RULES, {"news2": 8, "spo2": 88, "trauma": True})
    assert suggestion.code == "RED"
    assert suggestion.matched_rules[0] == "news2_critico"
    assert suggestion.score == 120

    only_spo2 = suggest_code(RULES, {"news2": 2, "spo2": 89})
    assert only_spo2.code == "ORANGE"
    assert only_spo2.matched_rules == ("ipoossia",)

    nothing = suggest_code(RULES, {"news2": 0, "spo2": 99})
    assert nothing.code is None


def test_triage_assignment_requires_override_reason() -> None:
    validate_triage_assignment(assigned="ORANGE", suggested="ORANGE", override_reason=None)
    validate_triage_assignment(
        assigned="GREEN",
        suggested="ORANGE",
        override_reason="Valutazione clinica differente",
    )
    with pytest.raises(AppError) as missing:
        validate_triage_assignment(
            assigned="GREEN", suggested="ORANGE", override_reason="breve"
        )
    assert missing.value.code == "er.triage_override_reason_required"

    with pytest.raises(AppError):
        validate_triage_assignment(assigned="PURPLE", suggested=None, override_reason=None)


def test_closure_rules() -> None:
    validate_closure(
        outcome="DISCHARGED", diagnosis="Cefalea tensiva", reason=None, destination=None
    )
    validate_closure(
        outcome="LEFT_BEFORE_VISIT",
        diagnosis=None,
        reason="Allontanamento volontario",
        destination=None,
    )
    with pytest.raises(AppError) as missing_diagnosis:
        validate_closure(
            outcome="DISCHARGED", diagnosis=None, reason=None, destination=None
        )
    assert missing_diagnosis.value.code == "er.closure_diagnosis_required"

    with pytest.raises(AppError) as missing_reason:
        validate_closure(
            outcome="REFUSED_CARE", diagnosis=None, reason="no", destination=None
        )
    assert missing_reason.value.code == "er.closure_reason_required"

    with pytest.raises(AppError) as missing_destination:
        validate_closure(
            outcome="TRANSFERRED", diagnosis=None, reason=None, destination=None
        )
    assert missing_destination.value.code == "er.closure_destination_required"

    assert closure_state("DECEASED") == "DECEASED"
    with pytest.raises(AppError):
        closure_state("UNKNOWN")


def test_times_overdue_and_ticket() -> None:
    start = datetime(2026, 3, 1, 10, 0)
    assert minutes_between(start, start + timedelta(minutes=35)) == 35
    assert minutes_between(None, start) is None
    assert is_overdue(
        triaged_at=start, target_minutes=30, now=start + timedelta(minutes=31)
    )
    assert not is_overdue(
        triaged_at=start, target_minutes=30, now=start + timedelta(minutes=30)
    )
    assert is_overdue(triaged_at=None, target_minutes=30, now=start) is False

    assert ticket_due_for("GREEN", exempt=False) is True
    assert ticket_due_for("RED", exempt=False) is False
    assert ticket_due_for("GREEN", exempt=True) is False


def test_overcrowding_levels() -> None:
    assert overcrowding_level(active=2, capacity=10, boarding=0, red=0) == "NORMAL"
    assert overcrowding_level(active=8, capacity=10, boarding=0, red=0) == "BUSY"
    assert overcrowding_level(active=10, capacity=10, boarding=0, red=0) == "OVERLOADED"
    assert overcrowding_level(active=1, capacity=10, boarding=3, red=0) == "OVERLOADED"
    assert overcrowding_level(active=1, capacity=0, boarding=0, red=0) == "UNKNOWN"
