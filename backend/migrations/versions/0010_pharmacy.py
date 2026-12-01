# SPDX-License-Identifier: AGPL-3.0-or-later
"""0010_pharmacy — farmacia e magazzino.

La giacenza è calcolata dai movimenti, che sono append-only (trigger).

Revision ID: 0010_pharmacy
Revises: 0009_lab
Create Date: 2026-11-26
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from opencare.db.triggers import create_pharmacy_triggers, drop_pharmacy_triggers
from opencare.db.types import EncryptedString

revision: str = "0010_pharmacy"
down_revision: str | None = "0009_lab"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "suppliers",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("vat_number", sa.String(length=32), nullable=True),
        sa.Column("email_enc", EncryptedString(), nullable=True),
        sa.Column("phone_enc", EncryptedString(), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_suppliers")),
        sa.UniqueConstraint("name", name=op.f("uq_suppliers_name")),
    )

    op.create_table(
        "pharmacy_items",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("kind", sa.String(length=12), nullable=False),
        sa.Column("unit", sa.String(length=24), nullable=False),
        sa.Column("atc_code", sa.String(length=16), nullable=True),
        sa.Column("controlled_drug", sa.Boolean(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "kind IN ('DRUG', 'DEVICE', 'SUPPLY', 'REAGENT')",
            name=op.f("ck_pharmacy_items_kind"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_pharmacy_items")),
        sa.UniqueConstraint("code", name="uq_pharmacy_items_code"),
    )

    op.create_table(
        "pharmacy_lots",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("item_id", sa.String(length=26), nullable=False),
        sa.Column("lot_number", sa.String(length=48), nullable=False),
        sa.Column("expiry_date", sa.Date(), nullable=False),
        sa.Column("quantity_received", sa.Integer(), nullable=False),
        sa.Column("unit_cost", sa.Numeric(precision=12, scale=4), nullable=True),
        sa.Column("supplier_id", sa.String(length=26), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "status IN ('ACTIVE', 'QUARANTINE', 'EXPIRED', 'EXHAUSTED')",
            name=op.f("ck_pharmacy_lots_status"),
        ),
        sa.CheckConstraint(
            "quantity_received >= 0", name=op.f("ck_pharmacy_lots_quantity_positive")
        ),
        sa.ForeignKeyConstraint(
            ["item_id"],
            ["pharmacy_items.id"],
            name=op.f("fk_pharmacy_lots_item_id_pharmacy_items"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["supplier_id"],
            ["suppliers.id"],
            name=op.f("fk_pharmacy_lots_supplier_id_suppliers"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_pharmacy_lots")),
        sa.UniqueConstraint("item_id", "lot_number", name="uq_pharmacy_lots_number"),
    )
    with op.batch_alter_table("pharmacy_lots", schema=None) as batch_op:
        batch_op.create_index(
            "ix_pharmacy_lots_expiry", ["expiry_date", "status"], unique=False
        )

    op.create_table(
        "stock_movements",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("item_id", sa.String(length=26), nullable=False),
        sa.Column("lot_id", sa.String(length=26), nullable=True),
        sa.Column("movement_type", sa.String(length=24), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("to_department_id", sa.String(length=26), nullable=True),
        sa.Column("to_patient_id", sa.String(length=26), nullable=True),
        sa.Column("er_access_id", sa.String(length=26), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("occurred_at", sa.DateTime(), nullable=False),
        sa.Column("actor_id", sa.String(length=26), nullable=False),
        sa.Column("reference_document", sa.String(length=80), nullable=True),
        sa.CheckConstraint(
            "movement_type IN ('RECEIPT', 'ISSUE_DEPARTMENT', 'ISSUE_PATIENT', "
            "'ISSUE_ER', 'RETURN', 'DISPOSAL_EXPIRED', 'ADJUSTMENT_INVENTORY')",
            name=op.f("ck_stock_movements_movement_type"),
        ),
        sa.CheckConstraint("quantity <> 0", name=op.f("ck_stock_movements_quantity_nonzero")),
        sa.ForeignKeyConstraint(
            ["item_id"],
            ["pharmacy_items.id"],
            name=op.f("fk_stock_movements_item_id_pharmacy_items"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["lot_id"],
            ["pharmacy_lots.id"],
            name=op.f("fk_stock_movements_lot_id_pharmacy_lots"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["to_department_id"],
            ["departments.id"],
            name=op.f("fk_stock_movements_to_department_id_departments"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["to_patient_id"],
            ["patients.id"],
            name=op.f("fk_stock_movements_to_patient_id_patients"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["er_access_id"],
            ["er_accesses.id"],
            name=op.f("fk_stock_movements_er_access_id_er_accesses"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["actor_id"],
            ["users.id"],
            name=op.f("fk_stock_movements_actor_id_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_stock_movements")),
    )
    with op.batch_alter_table("stock_movements", schema=None) as batch_op:
        batch_op.create_index(
            "ix_stock_movements_item", ["item_id", "occurred_at"], unique=False
        )
        batch_op.create_index(
            "ix_stock_movements_department",
            ["to_department_id", "occurred_at"],
            unique=False,
        )

    op.create_table(
        "stock_thresholds",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("item_id", sa.String(length=26), nullable=False),
        sa.Column("department_id", sa.String(length=26), nullable=True),
        sa.Column("min_quantity", sa.Integer(), nullable=False),
        sa.Column("reorder_quantity", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "min_quantity >= 0", name=op.f("ck_stock_thresholds_min_positive")
        ),
        sa.ForeignKeyConstraint(
            ["item_id"],
            ["pharmacy_items.id"],
            name=op.f("fk_stock_thresholds_item_id_pharmacy_items"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["department_id"],
            ["departments.id"],
            name=op.f("fk_stock_thresholds_department_id_departments"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_stock_thresholds")),
        sa.UniqueConstraint(
            "item_id", "department_id", name="uq_stock_thresholds_item_dept"
        ),
    )

    op.create_table(
        "emergency_kits",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("department_id", sa.String(length=26), nullable=True),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("last_checked_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["department_id"],
            ["departments.id"],
            name=op.f("fk_emergency_kits_department_id_departments"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_emergency_kits")),
        sa.UniqueConstraint("code", name="uq_emergency_kits_code"),
    )

    op.create_table(
        "emergency_kit_items",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("kit_id", sa.String(length=26), nullable=False),
        sa.Column("item_id", sa.String(length=26), nullable=False),
        sa.Column("required_quantity", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "required_quantity >= 1",
            name=op.f("ck_emergency_kit_items_required_positive"),
        ),
        sa.ForeignKeyConstraint(
            ["kit_id"],
            ["emergency_kits.id"],
            name=op.f("fk_emergency_kit_items_kit_id_emergency_kits"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["item_id"],
            ["pharmacy_items.id"],
            name=op.f("fk_emergency_kit_items_item_id_pharmacy_items"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_emergency_kit_items")),
        sa.UniqueConstraint("kit_id", "item_id", name="uq_emergency_kit_items_pair"),
    )

    op.create_table(
        "kit_checks",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("kit_id", sa.String(length=26), nullable=False),
        sa.Column("checked_at", sa.DateTime(), nullable=False),
        sa.Column("checked_by", sa.String(length=26), nullable=False),
        sa.Column("complete", sa.Boolean(), nullable=False),
        sa.Column("discrepancies_enc", EncryptedString(), nullable=True),
        sa.Column("signature_capture_id", sa.String(length=26), nullable=True),
        sa.ForeignKeyConstraint(
            ["kit_id"],
            ["emergency_kits.id"],
            name=op.f("fk_kit_checks_kit_id_emergency_kits"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["checked_by"],
            ["users.id"],
            name=op.f("fk_kit_checks_checked_by_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["signature_capture_id"],
            ["signature_captures.id"],
            name=op.f("fk_kit_checks_signature_capture_id_signature_captures"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_kit_checks")),
    )
    with op.batch_alter_table("kit_checks", schema=None) as batch_op:
        batch_op.create_index("ix_kit_checks_kit", ["kit_id", "checked_at"], unique=False)

    create_pharmacy_triggers(op)


def downgrade() -> None:
    drop_pharmacy_triggers(op)
    with op.batch_alter_table("kit_checks", schema=None) as batch_op:
        batch_op.drop_index("ix_kit_checks_kit")
    op.drop_table("kit_checks")
    op.drop_table("emergency_kit_items")
    op.drop_table("emergency_kits")
    op.drop_table("stock_thresholds")
    with op.batch_alter_table("stock_movements", schema=None) as batch_op:
        batch_op.drop_index("ix_stock_movements_department")
        batch_op.drop_index("ix_stock_movements_item")
    op.drop_table("stock_movements")
    with op.batch_alter_table("pharmacy_lots", schema=None) as batch_op:
        batch_op.drop_index("ix_pharmacy_lots_expiry")
    op.drop_table("pharmacy_lots")
    op.drop_table("pharmacy_items")
    op.drop_table("suppliers")
