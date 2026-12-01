# SPDX-License-Identifier: AGPL-3.0-or-later
"""Indice di ricerca pazienti: FTS5 trigram, trigger e immutabilità dello stato.

La tabella virtuale ha ``content='patients'`` (external content): il contenuto
resta nella tabella reale e l'indice contiene solo i termini. I tre trigger
mantengono l'indice allineato a ogni INSERT/UPDATE/DELETE, quindi nessun
processo applicativo deve ricordarsi di aggiornarlo.
"""

from __future__ import annotations

from typing import Any

PATIENT_FTS_TABLE = "patient_fts"

PATIENT_FTS_DDL = """
CREATE VIRTUAL TABLE IF NOT EXISTS patient_fts USING fts5(
    last_name,
    first_name,
    aliases,
    content='patients',
    content_rowid='rowid',
    tokenize='trigram remove_diacritics 1'
)
"""

PATIENT_FTS_TRIGGERS: tuple[tuple[str, str], ...] = (
    (
        "patients_fts_ai",
        """
        CREATE TRIGGER IF NOT EXISTS patients_fts_ai AFTER INSERT ON patients
        FOR EACH ROW
        BEGIN
            INSERT INTO patient_fts(rowid, last_name, first_name, aliases)
            VALUES (new.rowid, new.last_name, new.first_name, new.aliases);
        END
        """,
    ),
    (
        "patients_fts_ad",
        """
        CREATE TRIGGER IF NOT EXISTS patients_fts_ad AFTER DELETE ON patients
        FOR EACH ROW
        BEGIN
            INSERT INTO patient_fts(patient_fts, rowid, last_name, first_name, aliases)
            VALUES ('delete', old.rowid, old.last_name, old.first_name, old.aliases);
        END
        """,
    ),
    (
        "patients_fts_au",
        """
        CREATE TRIGGER IF NOT EXISTS patients_fts_au AFTER UPDATE ON patients
        FOR EACH ROW
        BEGIN
            INSERT INTO patient_fts(patient_fts, rowid, last_name, first_name, aliases)
            VALUES ('delete', old.rowid, old.last_name, old.first_name, old.aliases);
            INSERT INTO patient_fts(rowid, last_name, first_name, aliases)
            VALUES (new.rowid, new.last_name, new.first_name, new.aliases);
        END
        """,
    ),
)

PATIENT_HISTORY_TRIGGERS: tuple[tuple[str, str], ...] = (
    (
        # Append-only, con una sola eccezione: la chiusura dell'intervallo
        # (to_at da NULL a valore) quando si apre la riga successiva.
        "patient_status_history_no_update",
        """
        CREATE TRIGGER IF NOT EXISTS patient_status_history_no_update
        BEFORE UPDATE ON patient_status_history
        FOR EACH ROW
        WHEN OLD.to_at IS NOT NULL
            OR NEW.to_at IS NULL
            OR NEW.patient_id <> OLD.patient_id
            OR NEW.location_type <> OLD.location_type
            OR NEW.clinical_condition <> OLD.clinical_condition
            OR NEW.from_at <> OLD.from_at
            OR NEW.source_event <> OLD.source_event
        BEGIN
            SELECT RAISE(ABORT, 'patient_status_history is append-only');
        END
        """,
    ),
    (
        "patient_status_history_no_delete",
        """
        CREATE TRIGGER IF NOT EXISTS patient_status_history_no_delete
        BEFORE DELETE ON patient_status_history
        FOR EACH ROW
        BEGIN
            SELECT RAISE(ABORT, 'patient_status_history is append-only');
        END
        """,
    ),
)


def install_patient_search(connection: Any) -> None:
    """Crea tabella FTS, trigger di sincronizzazione e storico append-only."""
    connection.exec_driver_sql(PATIENT_FTS_DDL.strip())
    for _name, ddl in PATIENT_FTS_TRIGGERS + PATIENT_HISTORY_TRIGGERS:
        connection.exec_driver_sql(ddl.strip())


def rebuild_patient_search(connection: Any) -> None:
    """Ricostruisce l'indice FTS dal contenuto della tabella ``patients``."""
    connection.exec_driver_sql("INSERT INTO patient_fts(patient_fts) VALUES ('rebuild')")


def create_patient_search(op: Any) -> None:
    """Hook per le migrazioni Alembic."""
    op.execute(PATIENT_FTS_DDL.strip())
    for _name, ddl in PATIENT_FTS_TRIGGERS + PATIENT_HISTORY_TRIGGERS:
        op.execute(ddl.strip())


def drop_patient_search(op: Any) -> None:
    for name, _ddl in PATIENT_FTS_TRIGGERS + PATIENT_HISTORY_TRIGGERS:
        op.execute(f"DROP TRIGGER IF EXISTS {name}")
    op.execute(f"DROP TABLE IF EXISTS {PATIENT_FTS_TABLE}")
