# SPDX-License-Identifier: AGPL-3.0-or-later
"""Regole pure dell'anagrafica paziente (nessun I/O, nessun framework).

Contiene la normalizzazione usata dall'indice di ricerca, la validazione dei
codici fiscali italiani, la formattazione delle numerazioni e il punteggio di
somiglianza usato per proporre i duplicati. Tutto è testabile senza database
(ADR-03, ADR-09).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import date
from difflib import SequenceMatcher

from opencare.core.crypto import normalize_identifier

PROVISIONAL_LAST_NAME = "SCONOSCIUTO"
PROVISIONAL_FIRST_NAME = "SCONOSCIUTO"

_SPACES = re.compile(r"\s+")
# Gli apostrofi non sono cercabili: "D'Amico" e "Damico" devono coincidere.
_APOSTROPHES = re.compile(r"['\u2019]")
_CF_PATTERN = re.compile(
    r"^[A-Z]{6}[0-9LMNPQRSTUV]{2}[ABCDEHLMPRST][0-9LMNPQRSTUV]{2}"
    r"[A-Z][0-9LMNPQRSTUV]{3}[A-Z]$"
)
_CF_MONTH_LETTERS = "ABCDEHLMPRST"
_OMOCODIA_DIGITS = {
    "L": "0",
    "M": "1",
    "N": "2",
    "P": "3",
    "Q": "4",
    "R": "5",
    "S": "6",
    "T": "7",
    "U": "8",
    "V": "9",
}
_CF_ODD_VALUES = {
    "0": 1, "1": 0, "2": 5, "3": 7, "4": 9, "5": 13, "6": 15, "7": 17, "8": 19, "9": 21,
    "A": 1, "B": 0, "C": 5, "D": 7, "E": 9, "F": 13, "G": 15, "H": 17, "I": 19, "J": 21,
    "K": 2, "L": 4, "M": 18, "N": 20, "O": 11, "P": 3, "Q": 6, "R": 8, "S": 12, "T": 14,
    "U": 16, "V": 10, "W": 22, "X": 25, "Y": 24, "Z": 23,
}
_STP_PATTERN = re.compile(r"^STP[A-Z0-9]{8}$")
_ENI_PATTERN = re.compile(r"^ENI[A-Z0-9]{8}$")


def normalize_text(value: str) -> str:
    """Minuscolo, senza diacritici, spazi singoli (usato da ``search_normalized``)."""
    decomposed = unicodedata.normalize("NFKD", value)
    stripped = "".join(char for char in decomposed if not unicodedata.combining(char))
    without_apostrophes = _APOSTROPHES.sub("", stripped)
    return _SPACES.sub(" ", without_apostrophes.casefold()).strip()


def build_search_normalized(
    last_name: str, first_name: str, aliases: str | None = None
) -> str:
    """Compone la chiave di ricerca: cognome, nome e alias normalizzati."""
    parts = [normalize_text(last_name), normalize_text(first_name)]
    if aliases:
        parts.append(normalize_text(aliases))
    return " ".join(part for part in parts if part)


def age_years(birth_date: date | None, *, today: date | None = None) -> int | None:
    if birth_date is None:
        return None
    reference = today or date.today()
    years = reference.year - birth_date.year
    if (reference.month, reference.day) < (birth_date.month, birth_date.day):
        years -= 1
    return max(years, 0)


# -- codici fiscali -------------------------------------------------------


def normalize_fiscal_code(value: str) -> str:
    return normalize_identifier(value)


def _cf_check_character(code: str) -> str:
    total = 0
    for index, char in enumerate(code[:15], start=1):
        if index % 2 == 1:
            total += _CF_ODD_VALUES[char]
        else:
            total += int(char) if char.isdigit() else ord(char) - ord("A")
    return chr(ord("A") + total % 26)


def _is_omocodia(code: str) -> bool:
    numeric_slots = code[6:8] + code[9:11] + code[12:15]
    return any(char.isalpha() for char in numeric_slots)


def validate_fiscal_code(value: str) -> bool:
    """Verifica sintassi e carattere di controllo di un CF italiano.

    I codici in omocodia (cifre sostituite da lettere in caso di collisione)
    sono accettati sintatticamente ma non sottoposti al controllo del carattere
    finale, che nel codice originale è calcolato sulla forma numerica.
    """
    code = normalize_fiscal_code(value)
    if len(code) != 16 or not _CF_PATTERN.match(code):
        return False
    if code[8] not in _CF_MONTH_LETTERS:
        return False
    day_text = code[9:11]
    if _is_omocodia(code):
        day_text = "".join(_OMOCODIA_DIGITS.get(char, char) for char in day_text)
    if not day_text.isdigit() or not 1 <= int(day_text) <= 71:
        return False
    if _is_omocodia(code):
        return True
    return _cf_check_character(code) == code[15]


def validate_identifier(kind: str, value: str) -> bool:
    """Validazione per tipo di identificatore; ``OTHER`` richiede solo testo."""
    candidate = normalize_identifier(value)
    if not candidate:
        return False
    if kind == "FISCAL_CODE":
        return validate_fiscal_code(candidate)
    if kind == "STP":
        return bool(_STP_PATTERN.match(candidate))
    if kind == "ENI":
        return bool(_ENI_PATTERN.match(candidate))
    if kind == "HEALTH_CARD":
        return 4 <= len(candidate) <= 20 and candidate.isalnum()
    if kind == "PASSPORT":
        return 5 <= len(candidate) <= 20 and candidate.isalnum()
    return 2 <= len(candidate) <= 40


# -- numerazioni ----------------------------------------------------------


def format_chart_number(year: int, value: int) -> str:
    return f"CART-{year}-{value:06d}"


def format_provisional_code(year: int, value: int) -> str:
    return f"SCON-{year}-{value:06d}"


# -- duplicati ------------------------------------------------------------


@dataclass(frozen=True)
class DuplicateCandidate:
    """Confronto tra l'anagrafica in esame e un possibile duplicato."""

    patient_id: str
    score: int
    reasons: tuple[str, ...]


def name_similarity(left: str, right: str) -> float:
    return SequenceMatcher(None, normalize_text(left), normalize_text(right)).ratio()


def duplicate_score(
    *,
    last_name_a: str,
    first_name_a: str,
    birth_date_a: date | None,
    fiscal_code_a: str | None,
    last_name_b: str,
    first_name_b: str,
    birth_date_b: date | None,
    fiscal_code_b: str | None,
) -> tuple[int, tuple[str, ...]]:
    """Punteggio 0–100 e motivi, usato per proporre (mai fondere) i duplicati."""
    reasons: list[str] = []
    score = 0

    if fiscal_code_a and fiscal_code_b:
        if normalize_fiscal_code(fiscal_code_a) == normalize_fiscal_code(fiscal_code_b):
            return 100, ("fiscal_code",)
        reasons.append("fiscal_code_differs")
        score -= 20

    last_ratio = name_similarity(last_name_a, last_name_b)
    first_ratio = name_similarity(first_name_a, first_name_b)
    score += int(round((last_ratio * 0.45 + first_ratio * 0.25) * 100))
    if last_ratio >= 0.9:
        reasons.append("last_name")
    if first_ratio >= 0.9:
        reasons.append("first_name")

    if birth_date_a and birth_date_b:
        if birth_date_a == birth_date_b:
            score += 30
            reasons.append("birth_date")
        elif birth_date_a.year == birth_date_b.year:
            score += 10
            reasons.append("birth_year")

    return max(0, min(score, 100)), tuple(reasons)


def merge_blockers(
    *,
    source_status: str,
    target_status: str,
    source_id: str,
    target_id: str,
) -> str | None:
    """Motivo per cui la fusione non è ammessa, oppure ``None``."""
    if source_id == target_id:
        return "patient.merge_same_patient"
    if source_status != "ACTIVE":
        return "patient.merge_source_not_active"
    if target_status != "ACTIVE":
        return "patient.merge_target_not_active"
    return None
