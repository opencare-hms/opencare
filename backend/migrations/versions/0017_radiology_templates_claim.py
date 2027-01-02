# SPDX-License-Identifier: AGPL-3.0-or-later
"""0017_radiology_templates_claim — modelli di referto e presa in carico.

Aggiunge:

* ``radiology_report_templates``: testi di referto pronti per esame o modalità;
* ``radiology_studies.assigned_radiologist_id``: il radiologo che ha preso in
  carico l'esame, così due persone non scrivono la stessa bozza.

Revision ID: 0017_radiology_templates_claim
Revises: 0016_study_orthanc
Create Date: 2027-01-01
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0017_radiology_templates_claim"
down_revision: str | None = "0016_study_orthanc"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "radiology_report_templates",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("modality", sa.String(length=12), nullable=True),
        sa.Column("exam_id", sa.String(length=26), nullable=True),
        sa.Column("technique", sa.Text(), nullable=True),
        sa.Column("findings", sa.Text(), nullable=True),
        sa.Column("impression", sa.Text(), nullable=True),
        sa.Column("recommendation", sa.Text(), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["exam_id"], ["radiology_exams.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_radiology_report_templates_modality",
        "radiology_report_templates",
        ["modality", "active"],
    )
    with op.batch_alter_table("radiology_studies", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("assigned_radiologist_id", sa.String(length=26), nullable=True)
        )
        batch_op.create_foreign_key(
            "fk_radiology_studies_assigned_radiologist",
            "users",
            ["assigned_radiologist_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_index(
            "ix_radiology_studies_assigned", ["assigned_radiologist_id"]
        )


def downgrade() -> None:
    with op.batch_alter_table("radiology_studies", schema=None) as batch_op:
        batch_op.drop_index("ix_radiology_studies_assigned")
        batch_op.drop_constraint(
            "fk_radiology_studies_assigned_radiologist", type_="foreignkey"
        )
        batch_op.drop_column("assigned_radiologist_id")
    op.drop_index(
        "ix_radiology_report_templates_modality",
        table_name="radiology_report_templates",
    )
    op.drop_table("radiology_report_templates")
