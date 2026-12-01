# SPDX-License-Identifier: AGPL-3.0-or-later
"""Regole pure dell'anagrafica (nessun database, nessun framework)."""

from __future__ import annotations

from datetime import date

import pytest

from opencare.domain import enums
from opencare.domain.patient import (
    age_years,
    build_search_normalized,
    duplicate_score,
    format_chart_number,
    format_provisional_code,
    merge_blockers,
    name_similarity,
    normalize_fiscal_code,
    normalize_text,
    validate_fiscal_code,
    validate_identifier,
)


def test_normalize_text_rimuove_accenti_maiuscole_e_spazi() -> None:
    assert normalize_text("  Niccolò   D'Amico ") == "niccolo damico"
    assert normalize_text("DE  LUCA") == "de luca"


def test_search_normalized_unisce_cognome_nome_alias() -> None:
    assert (
        build_search_normalized("D'Amico", "Niccolò", "Nico")
        == "damico niccolo nico"
    )
    assert build_search_normalized("Rossi", "Mario") == "rossi mario"


def test_fiscal_code_valido_normalizzato() -> None:
    assert normalize_fiscal_code("mrt-mtt 25d09f205z") == "MRTMTT25D09F205Z"
    assert validate_fiscal_code("MRTMTT25D09F205Z") is True


@pytest.mark.parametrize(
    "code",
    [
        "MRTMTT25D09F205A",  # carattere di controllo errato
        "MRTMTT25Z09F205Z",  # mese inesistente
        "MRTMTT25D00F205Z",  # giorno zero
        "MRTMTT25D09F205",  # lunghezza errata
        "",
    ],
)
def test_fiscal_code_non_valido(code: str) -> None:
    assert validate_fiscal_code(code) is False


def test_identificatori_validati_per_tipo() -> None:
    assert validate_identifier("STP", "STP00001234") is True
    assert validate_identifier("STP", "STP123") is False
    assert validate_identifier("ENI", "ENI00005678") is True
    assert validate_identifier("HEALTH_CARD", "8038000012345678") is True
    assert validate_identifier("HEALTH_CARD", "12") is False
    assert validate_identifier("OTHER", "X1") is True


def test_numerazioni_progressive() -> None:
    assert format_chart_number(2026, 12) == "CART-2026-000012"
    assert format_provisional_code(2026, 3) == "SCON-2026-000003"


def test_eta_in_anni() -> None:
    assert age_years(date(2000, 6, 15), today=date(2026, 6, 14)) == 25
    assert age_years(date(2000, 6, 15), today=date(2026, 6, 15)) == 26
    assert age_years(None) is None


def test_somiglianza_nomi_indipendente_da_accenti() -> None:
    assert name_similarity("Niccolò", "niccolo") == 1.0


def test_duplicate_score_codice_fiscale_identico() -> None:
    score, reasons = duplicate_score(
        last_name_a="Monti",
        first_name_a="Mario",
        birth_date_a=date(1925, 4, 9),
        fiscal_code_a="MRTMTT25D09F205Z",
        last_name_b="Monti",
        first_name_b="Mario",
        birth_date_b=date(1925, 4, 9),
        fiscal_code_b="MRTMTT25D09F205Z",
    )
    assert score == 100
    assert reasons == ("fiscal_code",)


def test_duplicate_score_nome_e_data_uguali() -> None:
    score, reasons = duplicate_score(
        last_name_a="Rossi",
        first_name_a="Mario",
        birth_date_a=date(1980, 1, 1),
        fiscal_code_a=None,
        last_name_b="Rossi",
        first_name_b="Mario",
        birth_date_b=date(1980, 1, 1),
        fiscal_code_b=None,
    )
    assert score >= 60
    assert {"last_name", "first_name", "birth_date"} <= set(reasons)


def test_duplicate_score_persone_diverse() -> None:
    score, reasons = duplicate_score(
        last_name_a="Rossi",
        first_name_a="Mario",
        birth_date_a=date(1980, 1, 1),
        fiscal_code_a=None,
        last_name_b="Bianchi",
        first_name_b="Luigi",
        birth_date_b=date(1960, 5, 5),
        fiscal_code_b=None,
    )
    assert score < 60
    assert reasons == ()


def test_merge_blockers() -> None:
    assert merge_blockers(
        source_status="ACTIVE", target_status="ACTIVE", source_id="A", target_id="B"
    ) is None
    assert (
        merge_blockers(
            source_status="MERGED", target_status="ACTIVE", source_id="A", target_id="B"
        )
        == "patient.merge_source_not_active"
    )
    assert (
        merge_blockers(
            source_status="ACTIVE", target_status="DECEASED", source_id="A", target_id="B"
        )
        == "patient.merge_target_not_active"
    )
    assert (
        merge_blockers(
            source_status="ACTIVE", target_status="ACTIVE", source_id="A", target_id="A"
        )
        == "patient.merge_same_patient"
    )


def test_enum_domain_coerenti() -> None:
    assert enums.sql_in("status", enums.PATIENT_STATUSES) == (
        "status IN ('ACTIVE', 'MERGED', 'ANONYMIZED', 'DECEASED')"
    )
    assert "ALLERGY" in enums.ALERT_KINDS
    assert "IN_ER" in enums.LOCATION_TYPES
