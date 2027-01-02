# SPDX-License-Identifier: AGPL-3.0-or-later
"""0018_screening — screening oncologici.

Aggiunge:

* ``screening_programs``: programmi di screening (cervice, mammella, colon-retto);
* ``screening_invitations``: inviti, solleciti, appuntamenti, esiti e secondo livello;
* ``screening_exclusions``: esclusioni temporanee e definitive dalla popolazione bersaglio.

Revision ID: 0018_screening
Revises: 0017_radiology_templates_claim
Create Date: 2027-01-02
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0018_screening"
down_revision: str | None = "0017_radiology_templates_claim"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "screening_programs",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("code", sa.String(length=24), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("target_sex", sa.String(length=1), nullable=True),
        sa.Column("age_min", sa.Integer(), nullable=True),
        sa.Column("age_max", sa.Integer(), nullable=True),
        sa.Column("interval_months", sa.Integer(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_screening_programs"),
        sa.UniqueConstraint("code", name="uq_screening_programs_code"),
        sa.CheckConstraint(
            "kind IN ('CERVICAL', 'MAMMOGRAPHY', 'COLORECTAL', 'CARDIOVASCULAR', 'OTHER')",
            name="ck_screening_programs_kind",
        ),
        sa.CheckConstraint(
            "age_min IS NULL OR age_min BETWEEN 0 AND 120",
            name="ck_screening_programs_age_min_range",
        ),
        sa.CheckConstraint(
            "age_max IS NULL OR age_max BETWEEN 1 AND 120",
            name="ck_screening_programs_age_max_range",
        ),
        sa.CheckConstraint(
            "interval_months BETWEEN 1 AND 120",
            name="ck_screening_programs_interval_range",
        ),
    )
    op.create_table(
        "screening_invitations",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("program_id", sa.String(length=26), nullable=False),
        sa.Column("patient_id", sa.String(length=26), nullable=False),
        sa.Column("invitation_type", sa.String(length=12), nullable=False),
        sa.Column("status", sa.String(length=12), nullable=False),
        sa.Column("scheduled_on", sa.Date(), nullable=False),
        sa.Column("sent_on", sa.Date(), nullable=True),
        sa.Column("last_reminder_on", sa.Date(), nullable=True),
        sa.Column("remind_count", sa.Integer(), nullable=False),
        sa.Column("appointment_at", sa.DateTime(), nullable=True),
        sa.Column("performed_on", sa.Date(), nullable=True),
        sa.Column("outcome", sa.String(length=16), nullable=True),
        sa.Column("second_level_required", sa.Boolean(), nullable=False),
        sa.Column("second_level_on", sa.Date(), nullable=True),
        sa.Column("second_level_outcome", sa.String(length=16), nullable=True),
        sa.Column("notes_enc", sa.Text(), nullable=True),
        sa.Column("created_by", sa.String(length=26), nullable=False),
        sa.Column("closed_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["program_id"],
            ["screening_programs.id"],
            name="fk_screening_invitations_program_id_screening_programs",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["patient_id"],
            ["patients.id"],
            name="fk_screening_invitations_patient_id_patients",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name="fk_screening_invitations_created_by_users",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_screening_invitations"),
        sa.CheckConstraint(
            "invitation_type IN ('ROUTINE', 'RECALL', 'REMINDER')",
            name="ck_screening_invitations_invitation_type",
        ),
        sa.CheckConstraint(
            "status IN ('PLANNED', 'SENT', 'BOOKED', 'PERFORMED', 'REFUSED', 'NO_SHOW', 'CLOSED')",
            name="ck_screening_invitations_status",
        ),
        sa.CheckConstraint(
            "outcome IN ('NEGATIVE', 'POSITIVE', 'INADEQUATE', 'REFUSED', 'NO_SHOW')",
            name="ck_screening_invitations_outcome",
        ),
        sa.CheckConstraint(
            "second_level_outcome IS NULL OR second_level_outcome IN "
            "('NEGATIVE', 'BENIGN', 'MALIGNANT', 'INADEQUATE', 'OTHER')",
            name="ck_screening_invitations_second_level_outcome",
        ),
    )
    op.create_index(
        "ix_screening_invitations_program", "screening_invitations", ["program_id", "status"]
    )
    op.create_index(
        "ix_screening_invitations_patient", "screening_invitations", ["patient_id", "created_at"]
    )
    op.create_table(
        "screening_exclusions",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("program_id", sa.String(length=26), nullable=False),
        sa.Column("patient_id", sa.String(length=26), nullable=False),
        sa.Column("kind", sa.String(length=12), nullable=False),
        sa.Column("reason_enc", sa.Text(), nullable=True),
        sa.Column("starts_on", sa.Date(), nullable=False),
        sa.Column("ends_on", sa.Date(), nullable=True),
        sa.Column("created_by", sa.String(length=26), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["program_id"],
            ["screening_programs.id"],
            name="fk_screening_exclusions_program_id_screening_programs",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["patient_id"],
            ["patients.id"],
            name="fk_screening_exclusions_patient_id_patients",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name="fk_screening_exclusions_created_by_users",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_screening_exclusions"),
        sa.CheckConstraint(
            "kind IN ('TEMPORARY', 'PERMANENT')", name="ck_screening_exclusions_kind"
        ),
        sa.CheckConstraint(
            "ends_on IS NULL OR ends_on >= starts_on",
            name="ck_screening_exclusions_date_order",
        ),
    )
    op.create_index(
        "ix_screening_exclusions_program", "screening_exclusions", ["program_id", "patient_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_screening_exclusions_program", table_name="screening_exclusions")
    op.drop_table("screening_exclusions")
    op.drop_index("ix_screening_invitations_patient", table_name="screening_invitations")
    op.drop_index("ix_screening_invitations_program", table_name="screening_invitations")
    op.drop_table("screening_invitations")
    op.drop_table("screening_programs")
