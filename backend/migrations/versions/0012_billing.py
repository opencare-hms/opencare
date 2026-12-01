# SPDX-License-Identifier: AGPL-3.0-or-later
"""0012_billing — fatturazione, cassa, esenzioni e convenzioni.

``payments`` è append-only (trigger): un rimborso è un pagamento negativo
tipizzato ``REFUND``, mai una cancellazione.

Revision ID: 0012_billing
Revises: 0011_maternal
Create Date: 2026-11-26
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from opencare.db.triggers import create_billing_triggers, drop_billing_triggers
from opencare.db.types import EncryptedString

revision: str = "0012_billing"
down_revision: str | None = "0011_maternal"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

MONEY = sa.Numeric(precision=12, scale=2)


def upgrade() -> None:
    op.create_table(
        "exemption_codes",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("code", sa.String(length=16), nullable=False),
        sa.Column("description_key", sa.String(length=160), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_exemption_codes")),
        sa.UniqueConstraint("code", name="uq_exemption_codes_code"),
    )

    op.create_table(
        "patient_exemptions",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("patient_id", sa.String(length=26), nullable=False),
        sa.Column("exemption_code_id", sa.String(length=26), nullable=False),
        sa.Column("valid_from", sa.Date(), nullable=False),
        sa.Column("valid_to", sa.Date(), nullable=True),
        sa.Column("document_id", sa.String(length=26), nullable=True),
        sa.Column("created_by", sa.String(length=26), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "valid_to IS NULL OR valid_to >= valid_from",
            name=op.f("ck_patient_exemptions_period"),
        ),
        sa.ForeignKeyConstraint(
            ["patient_id"],
            ["patients.id"],
            name=op.f("fk_patient_exemptions_patient_id_patients"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["exemption_code_id"],
            ["exemption_codes.id"],
            name=op.f("fk_patient_exemptions_exemption_code_id_exemption_codes"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["clinical_documents.id"],
            name=op.f("fk_patient_exemptions_document_id_clinical_documents"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name=op.f("fk_patient_exemptions_created_by_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_patient_exemptions")),
    )
    with op.batch_alter_table("patient_exemptions", schema=None) as batch_op:
        batch_op.create_index(
            "ix_patient_exemptions_patient", ["patient_id", "valid_from"], unique=False
        )

    op.create_table(
        "insurance_agreements",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("discount_percent", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("valid_from", sa.Date(), nullable=True),
        sa.Column("valid_to", sa.Date(), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_insurance_agreements")),
        sa.UniqueConstraint("code", name="uq_insurance_agreements_code"),
    )

    op.create_table(
        "price_lists",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("valid_from", sa.Date(), nullable=True),
        sa.Column("valid_to", sa.Date(), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_price_lists")),
        sa.UniqueConstraint("code", name="uq_price_lists_code"),
    )

    op.create_table(
        "price_items",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("price_list_id", sa.String(length=26), nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("description_key", sa.String(length=160), nullable=False),
        sa.Column("amount", MONEY, nullable=False),
        sa.Column("kind", sa.String(length=12), nullable=False),
        sa.Column("ticket_applicable", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("amount >= 0", name=op.f("ck_price_items_amount_positive")),
        sa.CheckConstraint(
            "kind IN ('SERVICE', 'TICKET', 'DRUG', 'DEVICE', 'OTHER')",
            name=op.f("ck_price_items_kind"),
        ),
        sa.ForeignKeyConstraint(
            ["price_list_id"],
            ["price_lists.id"],
            name=op.f("fk_price_items_price_list_id_price_lists"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_price_items")),
        sa.UniqueConstraint("price_list_id", "code", name="uq_price_items_code"),
    )

    op.create_table(
        "cash_sessions",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("cashier_id", sa.String(length=26), nullable=False),
        sa.Column("opened_at", sa.DateTime(), nullable=False),
        sa.Column("closed_at", sa.DateTime(), nullable=True),
        sa.Column("opening_float", MONEY, nullable=False),
        sa.Column("counted_total", MONEY, nullable=True),
        sa.Column("expected_total", MONEY, nullable=True),
        sa.Column("difference", MONEY, nullable=True),
        sa.Column("status", sa.String(length=8), nullable=False),
        sa.Column("notes_enc", EncryptedString(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "status IN ('OPEN', 'CLOSED')", name=op.f("ck_cash_sessions_status")
        ),
        sa.ForeignKeyConstraint(
            ["cashier_id"],
            ["users.id"],
            name=op.f("fk_cash_sessions_cashier_id_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_cash_sessions")),
    )
    with op.batch_alter_table("cash_sessions", schema=None) as batch_op:
        batch_op.create_index(
            "ix_cash_sessions_cashier", ["cashier_id", "status"], unique=False
        )

    op.create_table(
        "charges",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("patient_id", sa.String(length=26), nullable=False),
        sa.Column("encounter_id", sa.String(length=26), nullable=True),
        sa.Column("er_access_id", sa.String(length=26), nullable=True),
        sa.Column("price_list_id", sa.String(length=26), nullable=True),
        sa.Column("insurance_agreement_id", sa.String(length=26), nullable=True),
        sa.Column("status", sa.String(length=8), nullable=False),
        sa.Column("total_amount", MONEY, nullable=False),
        sa.Column("paid_amount", MONEY, nullable=False),
        sa.Column("opened_at", sa.DateTime(), nullable=False),
        sa.Column("closed_at", sa.DateTime(), nullable=True),
        sa.Column("created_by", sa.String(length=26), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "status IN ('OPEN', 'CLOSED', 'VOID')", name=op.f("ck_charges_status")
        ),
        sa.ForeignKeyConstraint(
            ["patient_id"],
            ["patients.id"],
            name=op.f("fk_charges_patient_id_patients"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["encounter_id"],
            ["encounters.id"],
            name=op.f("fk_charges_encounter_id_encounters"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["er_access_id"],
            ["er_accesses.id"],
            name=op.f("fk_charges_er_access_id_er_accesses"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["price_list_id"],
            ["price_lists.id"],
            name=op.f("fk_charges_price_list_id_price_lists"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["insurance_agreement_id"],
            ["insurance_agreements.id"],
            name=op.f("fk_charges_insurance_agreement_id_insurance_agreements"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name=op.f("fk_charges_created_by_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_charges")),
    )
    with op.batch_alter_table("charges", schema=None) as batch_op:
        batch_op.create_index(
            "ix_charges_patient", ["patient_id", "opened_at"], unique=False
        )

    op.create_table(
        "charge_items",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("charge_id", sa.String(length=26), nullable=False),
        sa.Column("price_item_id", sa.String(length=26), nullable=True),
        sa.Column("description", sa.String(length=200), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("unit_amount", MONEY, nullable=False),
        sa.Column("amount", MONEY, nullable=False),
        sa.Column("ticket_exempt", sa.Boolean(), nullable=False),
        sa.Column("exemption_code_id", sa.String(length=26), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "quantity > 0", name=op.f("ck_charge_items_quantity_positive")
        ),
        sa.ForeignKeyConstraint(
            ["charge_id"],
            ["charges.id"],
            name=op.f("fk_charge_items_charge_id_charges"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["price_item_id"],
            ["price_items.id"],
            name=op.f("fk_charge_items_price_item_id_price_items"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["exemption_code_id"],
            ["exemption_codes.id"],
            name=op.f("fk_charge_items_exemption_code_id_exemption_codes"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_charge_items")),
    )
    with op.batch_alter_table("charge_items", schema=None) as batch_op:
        batch_op.create_index("ix_charge_items_charge", ["charge_id"], unique=False)

    op.create_table(
        "payments",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("charge_id", sa.String(length=26), nullable=False),
        sa.Column("method", sa.String(length=12), nullable=False),
        sa.Column("amount", MONEY, nullable=False),
        sa.Column("paid_at", sa.DateTime(), nullable=False),
        sa.Column("cash_session_id", sa.String(length=26), nullable=True),
        sa.Column("receipt_number", sa.String(length=32), nullable=True),
        sa.Column("received_by", sa.String(length=26), nullable=False),
        sa.Column("notes_enc", EncryptedString(), nullable=True),
        sa.CheckConstraint(
            "method IN ('CASH', 'CARD', 'POS', 'TRANSFER', 'REFUND')",
            name=op.f("ck_payments_method"),
        ),
        sa.CheckConstraint("amount <> 0", name=op.f("ck_payments_amount_nonzero")),
        sa.ForeignKeyConstraint(
            ["charge_id"],
            ["charges.id"],
            name=op.f("fk_payments_charge_id_charges"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["cash_session_id"],
            ["cash_sessions.id"],
            name=op.f("fk_payments_cash_session_id_cash_sessions"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["received_by"],
            ["users.id"],
            name=op.f("fk_payments_received_by_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_payments")),
    )
    with op.batch_alter_table("payments", schema=None) as batch_op:
        batch_op.create_index(
            "ix_payments_charge", ["charge_id", "paid_at"], unique=False
        )

    op.create_table(
        "invoices",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("charge_id", sa.String(length=26), nullable=False),
        sa.Column("number", sa.String(length=32), nullable=False),
        sa.Column("fiscal_data_json_enc", EncryptedString(), nullable=False),
        sa.Column("amount", MONEY, nullable=False),
        sa.Column("issued_at", sa.DateTime(), nullable=False),
        sa.Column("document_id", sa.String(length=26), nullable=True),
        sa.Column("status", sa.String(length=8), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "status IN ('ISSUED', 'VOID')", name=op.f("ck_invoices_status")
        ),
        sa.ForeignKeyConstraint(
            ["charge_id"],
            ["charges.id"],
            name=op.f("fk_invoices_charge_id_charges"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["clinical_documents.id"],
            name=op.f("fk_invoices_document_id_clinical_documents"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_invoices")),
        sa.UniqueConstraint("charge_id", name="uq_invoices_charge"),
        sa.UniqueConstraint("number", name="uq_invoices_number"),
    )

    create_billing_triggers(op)


def downgrade() -> None:
    drop_billing_triggers(op)
    op.drop_table("invoices")
    with op.batch_alter_table("payments", schema=None) as batch_op:
        batch_op.drop_index("ix_payments_charge")
    op.drop_table("payments")
    with op.batch_alter_table("charge_items", schema=None) as batch_op:
        batch_op.drop_index("ix_charge_items_charge")
    op.drop_table("charge_items")
    with op.batch_alter_table("charges", schema=None) as batch_op:
        batch_op.drop_index("ix_charges_patient")
    op.drop_table("charges")
    with op.batch_alter_table("cash_sessions", schema=None) as batch_op:
        batch_op.drop_index("ix_cash_sessions_cashier")
    op.drop_table("cash_sessions")
    op.drop_table("price_items")
    op.drop_table("price_lists")
    op.drop_table("insurance_agreements")
    with op.batch_alter_table("patient_exemptions", schema=None) as batch_op:
        batch_op.drop_index("ix_patient_exemptions_patient")
    op.drop_table("patient_exemptions")
    op.drop_table("exemption_codes")
