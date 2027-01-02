# SPDX-License-Identifier: AGPL-3.0-or-later
"""0019_surgery — blocco operatorio.

Aggiunge:

* ``operating_sessions``: sedute operatorie per sala e data;
* ``surgical_procedures``: lista operatoria con check-list di sicurezza,
  cartella anestesiologica e registro operatorio.

Revision ID: 0019_surgery
Revises: 0018_screening
Create Date: 2027-01-02
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0019_surgery"
down_revision: str | None = "0018_screening"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "operating_sessions",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("room_id", sa.String(length=26), nullable=True),
        sa.Column("session_date", sa.Date(), nullable=False),
        sa.Column("start_at", sa.DateTime(), nullable=True),
        sa.Column("end_at", sa.DateTime(), nullable=True),
        sa.Column("status", sa.String(length=12), nullable=False),
        sa.Column("notes_enc", sa.Text(), nullable=True),
        sa.Column("created_by", sa.String(length=26), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["room_id"],
            ["rooms.id"],
            name="fk_operating_sessions_room_id_rooms",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name="fk_operating_sessions_created_by_users",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_operating_sessions"),
        sa.CheckConstraint(
            "status IN ('PLANNED', 'IN_PROGRESS', 'CLOSED', 'CANCELLED')",
            name="ck_operating_sessions_status",
        ),
    )
    op.create_index(
        "ix_operating_sessions_day", "operating_sessions", ["session_date", "room_id"]
    )
    op.create_table(
        "surgical_procedures",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("session_id", sa.String(length=26), nullable=False),
        sa.Column("patient_id", sa.String(length=26), nullable=False),
        sa.Column("admission_id", sa.String(length=26), nullable=True),
        sa.Column("procedure_code", sa.String(length=16), nullable=True),
        sa.Column("procedure_name_enc", sa.Text(), nullable=False),
        sa.Column("urgency", sa.String(length=12), nullable=False),
        sa.Column("status", sa.String(length=12), nullable=False),
        sa.Column("scheduled_at", sa.DateTime(), nullable=True),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("ended_at", sa.DateTime(), nullable=True),
        sa.Column("surgeon_id", sa.String(length=26), nullable=True),
        sa.Column("anesthetist_id", sa.String(length=26), nullable=True),
        sa.Column("anesthesia_type", sa.String(length=12), nullable=False),
        sa.Column("asa_class", sa.Integer(), nullable=True),
        sa.Column("sign_in_at", sa.DateTime(), nullable=True),
        sa.Column("time_out_at", sa.DateTime(), nullable=True),
        sa.Column("sign_out_at", sa.DateTime(), nullable=True),
        sa.Column("anesthesia_enc", sa.Text(), nullable=True),
        sa.Column("report_enc", sa.Text(), nullable=True),
        sa.Column("specimens_count", sa.Integer(), nullable=True),
        sa.Column("blood_loss_ml", sa.Integer(), nullable=True),
        sa.Column("cancel_reason_enc", sa.Text(), nullable=True),
        sa.Column("created_by", sa.String(length=26), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["operating_sessions.id"],
            name="fk_surgical_procedures_session_id_operating_sessions",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["patient_id"],
            ["patients.id"],
            name="fk_surgical_procedures_patient_id_patients",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["admission_id"],
            ["admissions.id"],
            name="fk_surgical_procedures_admission_id_admissions",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["surgeon_id"],
            ["users.id"],
            name="fk_surgical_procedures_surgeon_id_users",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["anesthetist_id"],
            ["users.id"],
            name="fk_surgical_procedures_anesthetist_id_users",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name="fk_surgical_procedures_created_by_users",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_surgical_procedures"),
        sa.CheckConstraint(
            "status IN ('PLANNED', 'IN_PROGRESS', 'COMPLETED', 'CANCELLED')",
            name="ck_surgical_procedures_status",
        ),
        sa.CheckConstraint(
            "urgency IN ('ELECTIVE', 'URGENT', 'EMERGENCY')",
            name="ck_surgical_procedures_urgency",
        ),
        sa.CheckConstraint(
            "anesthesia_type IN ('NONE', 'LOCAL', 'SEDATION', 'SPINAL', 'GENERAL', 'OTHER')",
            name="ck_surgical_procedures_anesthesia_type",
        ),
        sa.CheckConstraint(
            "asa_class IS NULL OR asa_class BETWEEN 1 AND 5",
            name="ck_surgical_procedures_asa_range",
        ),
        sa.CheckConstraint(
            "specimens_count IS NULL OR specimens_count >= 0",
            name="ck_surgical_procedures_specimens_positive",
        ),
        sa.CheckConstraint(
            "blood_loss_ml IS NULL OR blood_loss_ml >= 0",
            name="ck_surgical_procedures_blood_loss_positive",
        ),
    )
    op.create_index(
        "ix_surgical_procedures_session", "surgical_procedures", ["session_id", "scheduled_at"]
    )
    op.create_index(
        "ix_surgical_procedures_patient", "surgical_procedures", ["patient_id", "scheduled_at"]
    )


def downgrade() -> None:
    op.drop_index("ix_surgical_procedures_patient", table_name="surgical_procedures")
    op.drop_index("ix_surgical_procedures_session", table_name="surgical_procedures")
    op.drop_table("surgical_procedures")
    op.drop_index("ix_operating_sessions_day", table_name="operating_sessions")
    op.drop_table("operating_sessions")
