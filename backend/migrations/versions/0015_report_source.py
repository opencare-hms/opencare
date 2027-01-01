# SPDX-License-Identifier: AGPL-3.0-or-later
"""0015_report_source — collegamento dei referti ai documenti di origine.

I referti di radiologia e di pronto soccorso vengono riportati nel registro
generale dei referti (``reports``). Le colonne ``source_type`` e ``source_id``
indicano da quale documento nasce il referto e impediscono duplicati.

Revision ID: 0015_report_source
Revises: 0014_structures
Create Date: 2027-01-01
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0015_report_source"
down_revision: str | None = "0014_structures"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("reports", schema=None) as batch_op:
        batch_op.add_column(sa.Column("source_type", sa.String(length=24), nullable=True))
        batch_op.add_column(sa.Column("source_id", sa.String(length=26), nullable=True))
        batch_op.create_unique_constraint(
            "uq_reports_source", ["source_type", "source_id"]
        )


def downgrade() -> None:
    with op.batch_alter_table("reports", schema=None) as batch_op:
        batch_op.drop_constraint("uq_reports_source", type_="unique")
        batch_op.drop_column("source_id")
        batch_op.drop_column("source_type")
