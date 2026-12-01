# SPDX-License-Identifier: AGPL-3.0-or-later
"""0014_structures — codice struttura e utenti distinti per struttura.

Ogni organizzazione diventa una "struttura" identificata da un codice digitato
al login. L'organizzazione dell'amministratore predefinito diventa la struttura
di setup ``SETUP01`` (Admin Setup). Lo username diventa univoco all'interno
della struttura, non più globalmente.

Revision ID: 0014_structures
Revises: 0013_radiology
Create Date: 2026-11-30
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0014_structures"
down_revision: str | None = "0013_radiology"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SETUP_STRUCTURE_CODE = "SETUP01"
SETUP_STRUCTURE_NAME = "Admin Setup"


def upgrade() -> None:
    with op.batch_alter_table("organizations", schema=None) as batch_op:
        batch_op.add_column(sa.Column("code", sa.String(length=16), nullable=True))

    bind = op.get_bind()

    # La struttura dell'amministratore predefinito diventa Admin Setup.
    bind.execute(
        sa.text(
            """
            UPDATE organizations
               SET code = :code, name = :name
             WHERE code IS NULL
               AND id = (
                   SELECT organization_id
                     FROM users
                    WHERE username = 'admin'
                    ORDER BY created_at
                    LIMIT 1
               )
            """
        ),
        {"code": SETUP_STRUCTURE_CODE, "name": SETUP_STRUCTURE_NAME},
    )
    if not bind.execute(
        sa.text("SELECT 1 FROM organizations WHERE code = :code LIMIT 1"),
        {"code": SETUP_STRUCTURE_CODE},
    ).first():
        bind.execute(
            sa.text(
                """
                UPDATE organizations
                   SET code = :code, name = :name
                 WHERE code IS NULL
                   AND id = (SELECT id FROM organizations ORDER BY id LIMIT 1)
                """
            ),
            {"code": SETUP_STRUCTURE_CODE, "name": SETUP_STRUCTURE_NAME},
        )

    # Eventuali altre organizzazioni ricevono un codice derivato dall'ID.
    bind.execute(
        sa.text(
            "UPDATE organizations SET code = 'ORG' || upper(substr(id, 1, 8)) "
            "WHERE code IS NULL"
        )
    )

    with op.batch_alter_table("organizations", schema=None) as batch_op:
        batch_op.alter_column(
            "code", existing_type=sa.String(length=16), nullable=False
        )
        batch_op.create_unique_constraint("uq_organizations_code", ["code"])
        batch_op.create_index("ix_organizations_code", ["code"], unique=False)

    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.drop_constraint("uq_users_username", type_="unique")
        batch_op.create_unique_constraint(
            "uq_users_org_username", ["organization_id", "username"]
        )


def downgrade() -> None:
    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.drop_constraint("uq_users_org_username", type_="unique")
        batch_op.create_unique_constraint("uq_users_username", ["username"])

    with op.batch_alter_table("organizations", schema=None) as batch_op:
        batch_op.drop_index("ix_organizations_code")
        batch_op.drop_constraint("uq_organizations_code", type_="unique")
        batch_op.drop_column("code")
