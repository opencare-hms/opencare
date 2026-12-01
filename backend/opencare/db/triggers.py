# SPDX-License-Identifier: AGPL-3.0-or-later
"""Trigger SQLite di immutabilità.

L'audit log è append-only anche se qualcuno apre il file con un client SQL:
i trigger ``BEFORE UPDATE``/``BEFORE DELETE`` abortiscono l'operazione. Le
migrazioni che ricreano ``audit_log`` devono reinstallarli.
"""

from __future__ import annotations

from typing import Any

from opencare.core.audit import GENESIS_HASH

AUDIT_LOG_TRIGGERS: tuple[tuple[str, str], ...] = (
    (
        "audit_log_no_update",
        """
        CREATE TRIGGER audit_log_no_update
        BEFORE UPDATE ON audit_log
        FOR EACH ROW
        BEGIN
            SELECT RAISE(ABORT, 'audit_log is append-only');
        END
        """,
    ),
    (
        "audit_log_no_delete",
        """
        CREATE TRIGGER audit_log_no_delete
        BEFORE DELETE ON audit_log
        FOR EACH ROW
        BEGIN
            SELECT RAISE(ABORT, 'audit_log is append-only');
        END
        """,
    ),
)


CLINICAL_NOTE_TRIGGERS: tuple[tuple[str, str], ...] = (
    (
        "clinical_notes_no_update",
        """
        CREATE TRIGGER IF NOT EXISTS clinical_notes_no_update
        BEFORE UPDATE ON clinical_notes
        FOR EACH ROW
        BEGIN
            SELECT RAISE(ABORT, 'clinical_notes is append-only');
        END
        """,
    ),
    (
        "clinical_notes_no_delete",
        """
        CREATE TRIGGER IF NOT EXISTS clinical_notes_no_delete
        BEFORE DELETE ON clinical_notes
        FOR EACH ROW
        BEGIN
            SELECT RAISE(ABORT, 'clinical_notes is append-only');
        END
        """,
    ),
)


def install_clinical_note_triggers(connection: Any) -> None:
    """Rende il diario clinico append-only anche via SQL diretto."""
    for _name, ddl in CLINICAL_NOTE_TRIGGERS:
        connection.exec_driver_sql(ddl.strip())


def create_clinical_note_triggers(op: Any) -> None:
    for _name, ddl in CLINICAL_NOTE_TRIGGERS:
        op.execute(ddl.strip())


def drop_clinical_note_triggers(op: Any) -> None:
    for name, _ddl in CLINICAL_NOTE_TRIGGERS:
        op.execute(f"DROP TRIGGER IF EXISTS {name}")


def _append_only(name: str, table: str) -> tuple[tuple[str, str], ...]:
    return (
        (
            f"{name}_no_update",
            f"""
        CREATE TRIGGER IF NOT EXISTS {name}_no_update
        BEFORE UPDATE ON {table}
        FOR EACH ROW
        BEGIN
            SELECT RAISE(ABORT, '{name} is append-only');
        END
        """,
        ),
        (
            f"{name}_no_delete",
            f"""
        CREATE TRIGGER IF NOT EXISTS {name}_no_delete
        BEFORE DELETE ON {table}
        FOR EACH ROW
        BEGIN
            SELECT RAISE(ABORT, '{name} is append-only');
        END
        """,
        ),
    )


ER_IMMUTABLE_TRIGGERS: tuple[tuple[str, str], ...] = (
    *_append_only("er_notes", "er_notes"),
    *_append_only("er_medication_admins", "er_medication_admins"),
    *_append_only("er_triages", "er_triages"),
    *_append_only("er_state_transitions", "er_state_transitions"),
)


def install_er_triggers(connection: Any) -> None:
    """Rende append-only diario, terapie, triage e storia degli stati PS."""
    for _name, ddl in ER_IMMUTABLE_TRIGGERS:
        connection.exec_driver_sql(ddl.strip())


def create_er_triggers(op: Any) -> None:
    for _name, ddl in ER_IMMUTABLE_TRIGGERS:
        op.execute(ddl.strip())


def drop_er_triggers(op: Any) -> None:
    for name, _ddl in ER_IMMUTABLE_TRIGGERS:
        op.execute(f"DROP TRIGGER IF EXISTS {name}")


REPORT_IMMUTABLE_TRIGGERS: tuple[tuple[str, str], ...] = (
    (
        "report_versions_guard_update",
        """
        CREATE TRIGGER IF NOT EXISTS report_versions_guard_update
        BEFORE UPDATE ON report_versions
        FOR EACH ROW
        WHEN OLD.status IN ('SIGNED', 'RECTIFIED', 'CANCELLED')
        BEGIN
            SELECT RAISE(ABORT, 'signed report version is immutable');
        END
        """,
    ),
    (
        "report_versions_no_delete_signed",
        """
        CREATE TRIGGER IF NOT EXISTS report_versions_no_delete_signed
        BEFORE DELETE ON report_versions
        FOR EACH ROW
        WHEN OLD.status IN ('SIGNED', 'RECTIFIED', 'CANCELLED')
        BEGIN
            SELECT RAISE(ABORT, 'signed report version cannot be deleted');
        END
        """,
    ),
    *_append_only("report_signatures", "report_signatures"),
    *_append_only("report_artifacts", "report_artifacts"),
    *_append_only("report_deliveries", "report_deliveries"),
)


DOCUMENT_IMMUTABLE_TRIGGERS: tuple[tuple[str, str], ...] = (
    (
        "document_versions_guard_update",
        """
        CREATE TRIGGER IF NOT EXISTS document_versions_guard_update
        BEFORE UPDATE ON document_versions
        FOR EACH ROW
        WHEN OLD.status IN ('ISSUED', 'SIGNED', 'RECTIFIED', 'CANCELLED')
            AND NOT (
                OLD.status = 'ISSUED'
                AND NEW.status = 'SIGNED'
                AND NEW.document_id = OLD.document_id
                AND NEW.version_no = OLD.version_no
                AND NEW.body_hash = OLD.body_hash
                AND NEW.author_id = OLD.author_id
                AND NEW.created_at = OLD.created_at
                AND NEW.rendered_html_enc IS OLD.rendered_html_enc
                AND NEW.data_json_enc IS OLD.data_json_enc
                AND NEW.rectification_reason_enc IS OLD.rectification_reason_enc
            )
        BEGIN
            SELECT RAISE(ABORT, 'issued document version is immutable');
        END
        """,
    ),
    (
        "document_versions_no_delete_issued",
        """
        CREATE TRIGGER IF NOT EXISTS document_versions_no_delete_issued
        BEFORE DELETE ON document_versions
        FOR EACH ROW
        WHEN OLD.status IN ('ISSUED', 'SIGNED', 'RECTIFIED', 'CANCELLED')
        BEGIN
            SELECT RAISE(ABORT, 'issued document version cannot be deleted');
        END
        """,
    ),
    *_append_only("document_signatures", "document_signatures"),
    *_append_only("document_artifacts", "document_artifacts"),
    *_append_only("signature_captures", "signature_captures"),
)


def install_document_triggers(connection: Any) -> None:
    """Immutabilità delle versioni emesse e registro firme/artefatti/capture."""
    for _name, ddl in DOCUMENT_IMMUTABLE_TRIGGERS:
        connection.exec_driver_sql(ddl.strip())


def create_document_triggers(op: Any) -> None:
    for _name, ddl in DOCUMENT_IMMUTABLE_TRIGGERS:
        op.execute(ddl.strip())


def drop_document_triggers(op: Any) -> None:
    for name, _ddl in DOCUMENT_IMMUTABLE_TRIGGERS:
        op.execute(f"DROP TRIGGER IF EXISTS {name}")


BUREAUCRACY_TRIGGERS: tuple[tuple[str, str], ...] = (
    (
        "protocol_entries_guard_update",
        """
        CREATE TRIGGER IF NOT EXISTS protocol_entries_guard_update
        BEFORE UPDATE ON protocol_entries
        FOR EACH ROW
        BEGIN
            SELECT RAISE(ABORT, 'protocol entry is immutable');
        END
        """,
    ),
    (
        "protocol_entries_no_delete",
        """
        CREATE TRIGGER IF NOT EXISTS protocol_entries_no_delete
        BEFORE DELETE ON protocol_entries
        FOR EACH ROW
        BEGIN
            SELECT RAISE(ABORT, 'protocol entry cannot be deleted');
        END
        """,
    ),
)


PHARMACY_TRIGGERS: tuple[tuple[str, str], ...] = _append_only(
    "stock_movements", "stock_movements"
)


def install_pharmacy_triggers(connection: Any) -> None:
    """I movimenti di magazzino sono append-only."""
    for _name, ddl in PHARMACY_TRIGGERS:
        connection.exec_driver_sql(ddl.strip())


def create_pharmacy_triggers(op: Any) -> None:
    for _name, ddl in PHARMACY_TRIGGERS:
        op.execute(ddl.strip())


def drop_pharmacy_triggers(op: Any) -> None:
    for name, _ddl in PHARMACY_TRIGGERS:
        op.execute(f"DROP TRIGGER IF EXISTS {name}")


BILLING_TRIGGERS: tuple[tuple[str, str], ...] = _append_only("payments", "payments")


def install_billing_triggers(connection: Any) -> None:
    """I pagamenti sono append-only: i rimborsi sono righe negative."""
    for _name, ddl in BILLING_TRIGGERS:
        connection.exec_driver_sql(ddl.strip())


def create_billing_triggers(op: Any) -> None:
    for _name, ddl in BILLING_TRIGGERS:
        op.execute(ddl.strip())


def drop_billing_triggers(op: Any) -> None:
    for name, _ddl in BILLING_TRIGGERS:
        op.execute(f"DROP TRIGGER IF EXISTS {name}")


def install_bureaucracy_triggers(connection: Any) -> None:
    """Registro di protocollo immutabile."""
    for _name, ddl in BUREAUCRACY_TRIGGERS:
        connection.exec_driver_sql(ddl.strip())


def create_bureaucracy_triggers(op: Any) -> None:
    for _name, ddl in BUREAUCRACY_TRIGGERS:
        op.execute(ddl.strip())


def drop_bureaucracy_triggers(op: Any) -> None:
    for name, _ddl in BUREAUCRACY_TRIGGERS:
        op.execute(f"DROP TRIGGER IF EXISTS {name}")


def install_report_triggers(connection: Any) -> None:
    """Immutabilità delle versioni firmate e registro firme/artefatti/consegne."""
    for _name, ddl in REPORT_IMMUTABLE_TRIGGERS:
        connection.exec_driver_sql(ddl.strip())


def create_report_triggers(op: Any) -> None:
    for _name, ddl in REPORT_IMMUTABLE_TRIGGERS:
        op.execute(ddl.strip())


def drop_report_triggers(op: Any) -> None:
    for name, _ddl in REPORT_IMMUTABLE_TRIGGERS:
        op.execute(f"DROP TRIGGER IF EXISTS {name}")


def install_core_triggers(connection: Any) -> None:
    """Installa i trigger su una connessione SQLAlchemy sincrona."""
    for _name, ddl in AUDIT_LOG_TRIGGERS:
        connection.exec_driver_sql(ddl)


def initialize_chain_head(connection: Any) -> None:
    """Crea la riga di testa della catena (idempotente)."""
    connection.exec_driver_sql(
        "INSERT OR IGNORE INTO audit_chain_head (id, last_seq, last_hash) "
        f"VALUES (1, 0, '{GENESIS_HASH}')"
    )


def create_core_triggers(op: Any) -> None:
    """Hook per le migrazioni Alembic."""
    for _name, ddl in AUDIT_LOG_TRIGGERS:
        op.execute(ddl.strip())


def drop_core_triggers(op: Any) -> None:
    for name, _ddl in AUDIT_LOG_TRIGGERS:
        op.execute(f"DROP TRIGGER IF EXISTS {name}")
