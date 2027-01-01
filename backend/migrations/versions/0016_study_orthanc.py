# SPDX-License-Identifier: AGPL-3.0-or-later
"""0016_study_orthanc — collegamento dello studio radiologico a Orthanc.

``radiology_studies.orthanc_study_id`` contiene l'identificativo dello studio
sul server DICOM Orthanc quando l'esame viene importato da lì. Il vincolo
univoco impedisce di importare due volte lo stesso studio.

Revision ID: 0016_study_orthanc
Revises: 0015_report_source
Create Date: 2027-01-01
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0016_study_orthanc"
down_revision: str | None = "0015_report_source"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("radiology_studies", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("orthanc_study_id", sa.String(length=64), nullable=True)
        )
        batch_op.create_unique_constraint(
            "uq_radiology_studies_orthanc", ["orthanc_study_id"]
        )


def downgrade() -> None:
    with op.batch_alter_table("radiology_studies", schema=None) as batch_op:
        batch_op.drop_constraint("uq_radiology_studies_orthanc", type_="unique")
        batch_op.drop_column("orthanc_study_id")
