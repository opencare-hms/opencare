# SPDX-License-Identifier: AGPL-3.0-or-later
"""Regole pure del Pronto Soccorso (nessun I/O).

Copre la macchina a stati dell'accesso PS (docs/03-state-machines.md §2), il
motore di suggerimento del codice colore (§3.2) e i calcoli dei tempi usati dal
tabellone e dalle metriche. Il suggerimento non viene mai applicato
automaticamente: l'infermiere conferma o motiva la deroga.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from opencare.core.errors import AppError
from opencare.domain import enums

TERMINAL_STATES = frozenset(enums.ER_TERMINAL_STATES)
ACTIVE_CARE_STATES = frozenset(enums.ER_ACTIVE_CARE_STATES)

# Transizioni ammesse (docs/03 §2.2). Le rettifiche straordinarie sono
# elencate a parte perché richiedono permesso dedicato e motivazione lunga.
ER_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "REGISTERED": ("WAITING_TRIAGE", "LEFT_BEFORE_VISIT", "REFUSED_CARE"),
    "WAITING_TRIAGE": ("TRIAGED", "LEFT_BEFORE_VISIT", "REFUSED_CARE"),
    "TRIAGED": (
        "IN_VISIT",
        "WAITING_ADMISSION",
        "DISCHARGED",
        "LEFT_BEFORE_VISIT",
        "LEFT_DURING_CARE",
        "REFUSED_CARE",
        "TRANSFERRED",
        "DECEASED",
    ),
    "IN_VISIT": (
        "IN_TREATMENT",
        "WAITING_EXAMS",
        "WAITING_CONSULT",
        "WAITING_ADMISSION",
        "DISCHARGED",
        "LEFT_DURING_CARE",
        "REFUSED_CARE",
        "TRANSFERRED",
        "DECEASED",
    ),
    "IN_TREATMENT": (
        "WAITING_EXAMS",
        "WAITING_CONSULT",
        "IN_OBSERVATION",
        "WAITING_ADMISSION",
        "DISCHARGED",
        "LEFT_DURING_CARE",
        "REFUSED_CARE",
        "TRANSFERRED",
        "DECEASED",
    ),
    "WAITING_EXAMS": (
        "IN_VISIT",
        "IN_TREATMENT",
        "WAITING_CONSULT",
        "WAITING_ADMISSION",
        "DISCHARGED",
        "LEFT_DURING_CARE",
        "REFUSED_CARE",
        "TRANSFERRED",
        "DECEASED",
    ),
    "WAITING_CONSULT": (
        "IN_VISIT",
        "IN_TREATMENT",
        "WAITING_ADMISSION",
        "DISCHARGED",
        "LEFT_DURING_CARE",
        "REFUSED_CARE",
        "TRANSFERRED",
        "DECEASED",
    ),
    "IN_OBSERVATION": (
        "IN_TREATMENT",
        "WAITING_ADMISSION",
        "DISCHARGED",
        "LEFT_DURING_CARE",
        "REFUSED_CARE",
        "TRANSFERRED",
        "DECEASED",
    ),
    "WAITING_ADMISSION": (
        "ADMITTED",
        "IN_TREATMENT",
        "DISCHARGED",
        "LEFT_DURING_CARE",
        "REFUSED_CARE",
        "TRANSFERRED",
        "DECEASED",
    ),
    "ADMITTED": (),
    "DISCHARGED": (),
    "TRANSFERRED": (),
    "LEFT_BEFORE_VISIT": (),
    "LEFT_DURING_CARE": (),
    "REFUSED_CARE": (),
    "DECEASED": (),
}

RECTIFICATION_TRANSITIONS: dict[tuple[str, str], int] = {
    ("DECEASED", "IN_TREATMENT"): 50,
    ("LEFT_BEFORE_VISIT", "WAITING_TRIAGE"): 20,
}

_TRANSITION_PERMISSIONS: dict[str, str] = {
    "WAITING_TRIAGE": "er.access.update",
    "TRIAGED": "er.triage.create",
    "IN_VISIT": "er.clinical.record",
    "IN_TREATMENT": "er.clinical.record",
    "WAITING_EXAMS": "er.clinical.record",
    "WAITING_CONSULT": "er.clinical.record",
    "IN_OBSERVATION": "er.clinical.record",
    "WAITING_ADMISSION": "adt.admission.create",
    "ADMITTED": "adt.admission.create",
    "DISCHARGED": "er.access.close",
    "LEFT_BEFORE_VISIT": "er.access.close",
    "LEFT_DURING_CARE": "er.access.close",
    "REFUSED_CARE": "er.access.close",
    "TRANSFERRED": "er.access.close",
    "DECEASED": "er.access.close",
}

CLOSURE_STATES = frozenset(enums.ER_CLOSURE_OUTCOMES)


def allowed_targets(state: str) -> tuple[str, ...]:
    return ER_TRANSITIONS.get(state, ())


def is_terminal(state: str) -> bool:
    return state in TERMINAL_STATES


def transition_permissions(from_state: str, to_state: str) -> tuple[str, ...]:
    """Permessi richiesti; il decesso richiede anche la registrazione clinica."""
    permissions = [_TRANSITION_PERMISSIONS.get(to_state, "er.clinical.record")]
    if to_state == "DECEASED":
        permissions.append("er.clinical.record")
    return tuple(dict.fromkeys(permissions))


def check_er_transition(
    current: str,
    target: str,
    *,
    permissions: Iterable[str],
    reason: str | None = None,
) -> None:
    """Verifica transizione, permessi e motivazione delle rettifiche."""
    rectification = RECTIFICATION_TRANSITIONS.get((current, target))
    if target not in allowed_targets(current) and rectification is None:
        raise AppError(
            409, "er.transition_invalid", {"from": current, "to": target}
        )
    granted = set(permissions)
    required = transition_permissions(current, target)
    missing = [code for code in required if code not in granted]
    if missing:
        raise AppError(403, "auth.forbidden", {"permission": missing[0]})
    rectify_min = rectification
    if rectify_min is not None:
        if "er.state.rectify" not in granted:
            raise AppError(403, "auth.forbidden", {"permission": "er.state.rectify"})
        if len((reason or "").strip()) < rectify_min:
            raise AppError(
                422,
                "er.rectify_reason_too_short",
                {"min_length": rectify_min},
            )


def closure_state(outcome: str) -> str:
    if outcome not in CLOSURE_STATES:
        raise AppError(422, "er.closure_outcome_invalid", {"outcome": outcome})
    return outcome


def ticket_due_for(code: str | None, *, exempt: bool) -> bool:
    """Ticket PS indicativo: esente per i codici rossi/arancioni e su richiesta."""
    if exempt:
        return False
    return code in ("BLUE", "GREEN", "WHITE")


def minutes_between(start: datetime | None, end: datetime | None) -> int | None:
    if start is None or end is None:
        return None
    return max(int((end - start).total_seconds() // 60), 0)


def is_overdue(
    *, triaged_at: datetime | None, target_minutes: int | None, now: datetime
) -> bool:
    if triaged_at is None or not target_minutes:
        return False
    elapsed = minutes_between(triaged_at, now) or 0
    return elapsed > target_minutes


@dataclass(frozen=True)
class TriageRuleSpec:
    name: str
    priority: int
    output_code: str
    score: int
    explanation_key: str
    conditions: tuple[Mapping[str, Any], ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class TriageSuggestion:
    code: str | None
    score: int
    matched_rules: tuple[str, ...]
    explanations: tuple[str, ...]
    components: dict[str, Any] = field(default_factory=dict)


def _matches(condition: Mapping[str, Any], facts: Mapping[str, Any]) -> bool:
    field_name = str(condition.get("field") or "")
    operator = str(condition.get("op") or "")
    expected = condition.get("value")
    actual = facts.get(field_name)
    if actual is None:
        return False
    if operator == "in":
        return actual in (expected or ())
    if operator in ("gte", "gt", "lte", "lt"):
        try:
            left = float(actual)
            right = float(expected)
        except (TypeError, ValueError):
            return False
        return {
            "gte": left >= right,
            "gt": left > right,
            "lte": left <= right,
            "lt": left < right,
        }[operator]
    if operator == "eq":
        return actual == expected
    if operator == "neq":
        return actual != expected
    return False


def suggest_code(
    rules: Sequence[TriageRuleSpec], facts: Mapping[str, Any]
) -> TriageSuggestion:
    """Applica le regole ordinate per priorità e restituisce il primo match."""
    matched: list[TriageRuleSpec] = []
    for rule in sorted(rules, key=lambda item: (item.priority, item.name)):
        if rule.conditions and all(
            _matches(condition, facts) for condition in rule.conditions
        ):
            matched.append(rule)
    if not matched:
        return TriageSuggestion(
            code=None, score=0, matched_rules=(), explanations=()
        )
    winner = matched[0]
    return TriageSuggestion(
        code=winner.output_code,
        score=sum(rule.score for rule in matched),
        matched_rules=tuple(rule.name for rule in matched),
        explanations=tuple(rule.explanation_key for rule in matched),
    )


def validate_triage_assignment(
    *,
    assigned: str,
    suggested: str | None,
    override_reason: str | None,
) -> None:
    """Il codice deve esistere; la deroga al suggerimento va motivata (≥ 10)."""
    if assigned not in enums.TRIAGE_COLORS:
        raise AppError(422, "er.triage_code_invalid", {"code": assigned})
    if suggested and assigned != suggested:
        if len((override_reason or "").strip()) < 10:
            raise AppError(
                422,
                "er.triage_override_reason_required",
                {"suggested": suggested, "assigned": assigned},
            )


def validate_closure(
    *,
    outcome: str,
    diagnosis: str | None,
    reason: str | None,
    destination: str | None,
) -> None:
    closure_state(outcome)
    if outcome == "DISCHARGED" and len((diagnosis or "").strip()) < 3:
        raise AppError(422, "er.closure_diagnosis_required")
    if outcome.startswith("LEFT_") or outcome == "REFUSED_CARE":
        if len((reason or "").strip()) < 10:
            raise AppError(422, "er.closure_reason_required", {"min_length": 10})
    if outcome == "TRANSFERRED" and len((destination or "").strip()) < 3:
        raise AppError(422, "er.closure_destination_required")


def overcrowding_level(*, active: int, capacity: int, boarding: int, red: int) -> str:
    """Livello operativo derivato da occupazione, boarding e codici rossi."""
    if capacity <= 0:
        return "UNKNOWN"
    ratio = active / capacity
    if ratio >= 1.0 or boarding >= 3 or red >= 3:
        return "OVERLOADED"
    if ratio >= 0.75 or boarding >= 1 or red >= 2:
        return "BUSY"
    return "NORMAL"
