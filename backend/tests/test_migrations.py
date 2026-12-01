# SPDX-License-Identifier: AGPL-3.0-or-later
"""Le migrazioni sono applicabili e reversibili (criterio di uscita Fase 1)."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from alembic import command
from alembic.config import Config

from opencare.core.audit import GENESIS_HASH
from opencare.core.config import Settings
from tests.support import TEST_KEY

BACKEND_ROOT = Path(__file__).resolve().parents[1]


def _config(database_path: Path, settings: Settings) -> Config:
    config = Config(str(BACKEND_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_ROOT / "migrations"))
    config.attributes["sqlalchemy_url"] = (
        f"sqlite+aiosqlite:///{database_path.as_posix()}"
    )
    config.attributes["settings"] = settings
    return config


def test_upgrade_creates_schema_and_downgrade_removes_it(tmp_path) -> None:
    database_path = tmp_path / "migration.db"
    settings = Settings(
        _env_file=None,
        environment="test",
        master_key=TEST_KEY,
        database_url=f"sqlite+aiosqlite:///{database_path.as_posix()}",
    )
    config = _config(database_path, settings)

    command.upgrade(config, "head")

    connection = sqlite3.connect(database_path)
    try:
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
        assert {
            "organizations",
            "users",
            "roles",
            "permissions",
            "user_roles",
            "role_permissions",
            "user_sessions",
            "break_glass_grants",
            "audit_log",
            "audit_chain_head",
            "departments",
            "rooms",
            "beds",
            "patients",
            "patient_identifiers",
            "patient_alerts",
            "patient_consents",
            "patient_status",
            "patient_status_history",
            "patient_merges",
            "patient_next_of_kin",
            "sequence_counters",
            "patient_fts",
            "encounters",
            "admissions",
            "bed_assignments",
            "transfers",
            "discharge_types",
            "diagnoses",
            "interventions",
            "clinical_notes",
            "observations",
            "nursing_handovers",
            "er_accesses",
            "er_triages",
            "er_state_transitions",
            "er_notes",
            "er_assignments",
            "er_closures",
            "er_consultations",
            "er_procedures",
            "er_medication_admins",
            "er_family_communications",
            "triage_codes",
            "triage_rules",
            "fast_tracks",
        } <= tables

        triggers = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'trigger'"
            )
        }
        assert {
            "audit_log_no_update",
            "audit_log_no_delete",
            "patients_fts_ai",
            "patients_fts_au",
            "patients_fts_ad",
            "patient_status_history_no_update",
            "patient_status_history_no_delete",
            "clinical_notes_no_update",
            "clinical_notes_no_delete",
            "er_notes_no_update",
            "er_notes_no_delete",
            "er_medication_admins_no_update",
            "er_medication_admins_no_delete",
            "er_triages_no_update",
            "er_state_transitions_no_update",
        } <= triggers

        head = connection.execute(
            "SELECT last_seq, last_hash FROM audit_chain_head WHERE id = 1"
        ).fetchone()
        assert head == (0, GENESIS_HASH)
    finally:
        connection.close()

    command.downgrade(config, "base")

    connection = sqlite3.connect(database_path)
    try:
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
        assert "users" not in tables
        assert "audit_log" not in tables
        assert "patients" not in tables
        assert "patient_fts" not in tables
        assert "patient_status_history" not in tables
        assert "admissions" not in tables
        assert "clinical_notes" not in tables
        assert "er_accesses" not in tables
        assert "triage_codes" not in tables
        assert "alembic_version" in tables
    finally:
        connection.close()
