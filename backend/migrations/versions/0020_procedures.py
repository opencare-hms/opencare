# SPDX-License-Identifier: AGPL-3.0-or-later
"""0020_procedures — catalogo prestazioni e prestazioni del ricovero.

Aggiunge:

* ``healthcare_procedures``: nomenclatore delle prestazioni sanitarie;
* ``admission_procedures``: prestazioni erogate durante un ricovero.

Revision ID: 0020_procedures
Revises: 0019_surgery
Create Date: 2027-01-02
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0020_procedures"
down_revision: str | None = "0019_surgery"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "healthcare_procedures",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("category", sa.String(length=16), nullable=False),
        sa.Column("tariff", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_healthcare_procedures"),
        sa.UniqueConstraint("code", name="uq_healthcare_procedures_code"),
        sa.CheckConstraint(
            "category IN ('VISIT', 'DIAGNOSTIC', 'LAB', 'SURGERY', 'THERAPY', "
            "'REHABILITATION', 'NURSING', 'OTHER')",
            name="category",
        ),
    )
    op.create_index(
        "ix_healthcare_procedures_category",
        "healthcare_procedures",
        ["category", "active"],
    )
    op.create_table(
        "admission_procedures",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("admission_id", sa.String(length=26), nullable=False),
        sa.Column("procedure_id", sa.String(length=26), nullable=False),
        sa.Column("performed_on", sa.Date(), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("notes_enc", sa.Text(), nullable=True),
        sa.Column("recorded_by", sa.String(length=26), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["admission_id"],
            ["admissions.id"],
            name="fk_admission_procedures_admission_id_admissions",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["procedure_id"],
            ["healthcare_procedures.id"],
            name="fk_admission_procedures_procedure_id_healthcare_procedures",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["recorded_by"],
            ["users.id"],
            name="fk_admission_procedures_recorded_by_users",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_admission_procedures"),
        sa.CheckConstraint("quantity >= 1", name="quantity_positive"),
    )
    op.create_index(
        "ix_admission_procedures_admission",
        "admission_procedures",
        ["admission_id", "performed_on"],
    )
    op.create_index(
        "ix_admission_procedures_procedure", "admission_procedures", ["procedure_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_admission_procedures_procedure", table_name="admission_procedures")
    op.drop_index("ix_admission_procedures_admission", table_name="admission_procedures")
    op.drop_table("admission_procedures")
    op.drop_index("ix_healthcare_procedures_category", table_name="healthcare_procedures")
    op.drop_table("healthcare_procedures")
