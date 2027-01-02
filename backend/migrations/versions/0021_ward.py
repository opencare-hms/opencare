# SPDX-License-Identifier: AGPL-3.0-or-later
"""0021_ward — degenza (consulenze, terapia, bilancio idrico, score, social).

Aggiunge:

* ``admission_consultations``: richieste di consulenza in reparto;
* ``therapy_prescriptions`` / ``therapy_administrations``: Scheda Unica di Terapia;
* ``fluid_balances``: bilancio idrico;
* ``clinical_scores``: SOFA/NEWS2 con andamento;
* ``user_dashboard_preferences``, ``chat_messages``, ``bulletin_posts``: area social;
* ``surgery_observations``, ``surgery_medications``, ``surgery_fluids``,
  ``surgery_materials``, ``surgery_item_counts``: blocco operatorio esteso;
* colonne strutturate di anestesia e registro su ``surgical_procedures``.

Revision ID: 0021_ward
Revises: 0020_procedures
Create Date: 2027-01-02
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0021_ward"
down_revision: str | None = "0020_procedures"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "admission_consultations",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("admission_id", sa.String(length=26), nullable=False),
        sa.Column("specialty", sa.String(length=80), nullable=False),
        sa.Column("reason_enc", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=12), nullable=False),
        sa.Column("request_notes_enc", sa.Text(), nullable=True),
        sa.Column("response_enc", sa.Text(), nullable=True),
        sa.Column("requested_by", sa.String(length=26), nullable=False),
        sa.Column("requested_at", sa.DateTime(), nullable=False),
        sa.Column("responded_by", sa.String(length=26), nullable=True),
        sa.Column("responded_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_admission_consultations"),
        sa.CheckConstraint(
            "status IN ('REQUESTED', 'DONE', 'CANCELLED')",
            name="ck_admission_consultations_status",
        ),
        sa.ForeignKeyConstraint(
            ["admission_id"],
            ["admissions.id"],
            name="fk_admission_consultations_admission_id_admissions",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["requested_by"],
            ["users.id"],
            name="fk_admission_consultations_requested_by_users",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["responded_by"],
            ["users.id"],
            name="fk_admission_consultations_responded_by_users",
            ondelete="RESTRICT",
        ),
    )
    op.create_index(
        "ix_admission_consultations_admission",
        "admission_consultations",
        ["admission_id", "requested_at"],
    )

    op.create_table(
        "therapy_prescriptions",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("admission_id", sa.String(length=26), nullable=False),
        sa.Column("drug_name_enc", sa.Text(), nullable=False),
        sa.Column("dose", sa.String(length=80), nullable=False),
        sa.Column("route", sa.String(length=40), nullable=False),
        sa.Column("frequency", sa.String(length=80), nullable=True),
        sa.Column("schedule_times", sa.Text(), nullable=False),
        sa.Column("start_at", sa.DateTime(), nullable=False),
        sa.Column("end_at", sa.DateTime(), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("notes_enc", sa.Text(), nullable=True),
        sa.Column("prescribed_by", sa.String(length=26), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_therapy_prescriptions"),
        sa.CheckConstraint(
            "schedule_times <> ''", name="ck_therapy_prescriptions_schedule_times_required"
        ),
        sa.ForeignKeyConstraint(
            ["admission_id"],
            ["admissions.id"],
            name="fk_therapy_prescriptions_admission_id_admissions",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["prescribed_by"],
            ["users.id"],
            name="fk_therapy_prescriptions_prescribed_by_users",
            ondelete="RESTRICT",
        ),
    )
    op.create_index(
        "ix_therapy_prescriptions_admission",
        "therapy_prescriptions",
        ["admission_id", "active"],
    )

    op.create_table(
        "therapy_administrations",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("prescription_id", sa.String(length=26), nullable=False),
        sa.Column("admission_id", sa.String(length=26), nullable=False),
        sa.Column("scheduled_for", sa.DateTime(), nullable=False),
        sa.Column("status", sa.String(length=12), nullable=False),
        sa.Column("administered_at", sa.DateTime(), nullable=True),
        sa.Column("administered_by", sa.String(length=26), nullable=False),
        sa.Column("notes_enc", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_therapy_administrations"),
        sa.CheckConstraint(
            "status IN ('GIVEN', 'REFUSED', 'OMITTED')",
            name="ck_therapy_administrations_status",
        ),
        sa.ForeignKeyConstraint(
            ["prescription_id"],
            ["therapy_prescriptions.id"],
            name="fk_therapy_administrations_prescription_id_therapy_prescriptions",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["admission_id"],
            ["admissions.id"],
            name="fk_therapy_administrations_admission_id_admissions",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["administered_by"],
            ["users.id"],
            name="fk_therapy_administrations_administered_by_users",
            ondelete="RESTRICT",
        ),
    )
    op.create_index(
        "ix_therapy_administrations_prescription",
        "therapy_administrations",
        ["prescription_id", "scheduled_for"],
    )

    op.create_table(
        "fluid_balances",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("admission_id", sa.String(length=26), nullable=False),
        sa.Column("recorded_at", sa.DateTime(), nullable=False),
        sa.Column("intake_oral_ml", sa.Integer(), nullable=False),
        sa.Column("intake_iv_ml", sa.Integer(), nullable=False),
        sa.Column("intake_other_ml", sa.Integer(), nullable=False),
        sa.Column("output_urine_ml", sa.Integer(), nullable=False),
        sa.Column("output_drain_ml", sa.Integer(), nullable=False),
        sa.Column("output_other_ml", sa.Integer(), nullable=False),
        sa.Column("notes_enc", sa.Text(), nullable=True),
        sa.Column("recorded_by", sa.String(length=26), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_fluid_balances"),
        sa.ForeignKeyConstraint(
            ["admission_id"],
            ["admissions.id"],
            name="fk_fluid_balances_admission_id_admissions",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["recorded_by"],
            ["users.id"],
            name="fk_fluid_balances_recorded_by_users",
            ondelete="RESTRICT",
        ),
    )
    op.create_index(
        "ix_fluid_balances_admission", "fluid_balances", ["admission_id", "recorded_at"]
    )

    op.create_table(
        "clinical_scores",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("admission_id", sa.String(length=26), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("inputs_enc", sa.Text(), nullable=False),
        sa.Column("total", sa.Integer(), nullable=False),
        sa.Column("components_enc", sa.Text(), nullable=False),
        sa.Column("recorded_at", sa.DateTime(), nullable=False),
        sa.Column("recorded_by", sa.String(length=26), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_clinical_scores"),
        sa.CheckConstraint("kind IN ('SOFA', 'NEWS2')", name="ck_clinical_scores_kind"),
        sa.ForeignKeyConstraint(
            ["admission_id"],
            ["admissions.id"],
            name="fk_clinical_scores_admission_id_admissions",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["recorded_by"],
            ["users.id"],
            name="fk_clinical_scores_recorded_by_users",
            ondelete="RESTRICT",
        ),
    )
    op.create_index(
        "ix_clinical_scores_admission", "clinical_scores", ["admission_id", "recorded_at"]
    )

    op.create_table(
        "user_dashboard_preferences",
        sa.Column("user_id", sa.String(length=26), nullable=False),
        sa.Column("widgets_json", sa.Text(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("user_id", name="pk_user_dashboard_preferences"),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_user_dashboard_preferences_user_id_users",
            ondelete="CASCADE",
        ),
    )

    op.create_table(
        "chat_messages",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("department_id", sa.String(length=26), nullable=True),
        sa.Column("author_id", sa.String(length=26), nullable=False),
        sa.Column("body_enc", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_chat_messages"),
        sa.ForeignKeyConstraint(
            ["department_id"],
            ["departments.id"],
            name="fk_chat_messages_department_id_departments",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["author_id"],
            ["users.id"],
            name="fk_chat_messages_author_id_users",
            ondelete="RESTRICT",
        ),
    )
    op.create_index("ix_chat_messages_created", "chat_messages", ["created_at"])

    op.create_table(
        "bulletin_posts",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("author_id", sa.String(length=26), nullable=False),
        sa.Column("title_enc", sa.Text(), nullable=False),
        sa.Column("body_enc", sa.Text(), nullable=False),
        sa.Column("pinned", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_bulletin_posts"),
        sa.ForeignKeyConstraint(
            ["author_id"],
            ["users.id"],
            name="fk_bulletin_posts_author_id_users",
            ondelete="RESTRICT",
        ),
    )

    op.create_table(
        "surgery_observations",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("procedure_id", sa.String(length=26), nullable=False),
        sa.Column("values_json_enc", sa.Text(), nullable=False),
        sa.Column("measured_at", sa.DateTime(), nullable=False),
        sa.Column("recorded_by", sa.String(length=26), nullable=False),
        sa.Column("news2_score", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_surgery_observations"),
        sa.ForeignKeyConstraint(
            ["procedure_id"],
            ["surgical_procedures.id"],
            name="fk_surgery_observations_procedure_id_surgical_procedures",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["recorded_by"],
            ["users.id"],
            name="fk_surgery_observations_recorded_by_users",
            ondelete="RESTRICT",
        ),
    )
    op.create_index(
        "ix_surgery_observations_procedure",
        "surgery_observations",
        ["procedure_id", "measured_at"],
    )

    op.create_table(
        "surgery_medications",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("procedure_id", sa.String(length=26), nullable=False),
        sa.Column("drug_name_enc", sa.Text(), nullable=False),
        sa.Column("dose", sa.String(length=80), nullable=False),
        sa.Column("route", sa.String(length=40), nullable=False),
        sa.Column("administered_at", sa.DateTime(), nullable=False),
        sa.Column("recorded_by", sa.String(length=26), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_surgery_medications"),
        sa.ForeignKeyConstraint(
            ["procedure_id"],
            ["surgical_procedures.id"],
            name="fk_surgery_medications_procedure_id_surgical_procedures",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["recorded_by"],
            ["users.id"],
            name="fk_surgery_medications_recorded_by_users",
            ondelete="RESTRICT",
        ),
    )
    op.create_index(
        "ix_surgery_medications_procedure",
        "surgery_medications",
        ["procedure_id", "administered_at"],
    )

    op.create_table(
        "surgery_fluids",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("procedure_id", sa.String(length=26), nullable=False),
        sa.Column("recorded_at", sa.DateTime(), nullable=False),
        sa.Column("intake_ml", sa.Integer(), nullable=False),
        sa.Column("output_ml", sa.Integer(), nullable=False),
        sa.Column("notes_enc", sa.Text(), nullable=True),
        sa.Column("recorded_by", sa.String(length=26), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_surgery_fluids"),
        sa.ForeignKeyConstraint(
            ["procedure_id"],
            ["surgical_procedures.id"],
            name="fk_surgery_fluids_procedure_id_surgical_procedures",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["recorded_by"],
            ["users.id"],
            name="fk_surgery_fluids_recorded_by_users",
            ondelete="RESTRICT",
        ),
    )
    op.create_index(
        "ix_surgery_fluids_procedure", "surgery_fluids", ["procedure_id", "recorded_at"]
    )

    op.create_table(
        "surgery_materials",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("procedure_id", sa.String(length=26), nullable=False),
        sa.Column("item_id", sa.String(length=26), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("movement_id", sa.String(length=26), nullable=True),
        sa.Column("notes_enc", sa.Text(), nullable=True),
        sa.Column("recorded_by", sa.String(length=26), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_surgery_materials"),
        sa.ForeignKeyConstraint(
            ["procedure_id"],
            ["surgical_procedures.id"],
            name="fk_surgery_materials_procedure_id_surgical_procedures",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["item_id"],
            ["pharmacy_items.id"],
            name="fk_surgery_materials_item_id_pharmacy_items",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["movement_id"],
            ["stock_movements.id"],
            name="fk_surgery_materials_movement_id_stock_movements",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["recorded_by"],
            ["users.id"],
            name="fk_surgery_materials_recorded_by_users",
            ondelete="RESTRICT",
        ),
    )
    op.create_index(
        "ix_surgery_materials_procedure",
        "surgery_materials",
        ["procedure_id", "created_at"],
    )

    op.create_table(
        "surgery_item_counts",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("procedure_id", sa.String(length=26), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("item_name_enc", sa.Text(), nullable=False),
        sa.Column("initial_count", sa.Integer(), nullable=False),
        sa.Column("final_count", sa.Integer(), nullable=False),
        sa.Column("correct", sa.Boolean(), nullable=False),
        sa.Column("notes_enc", sa.Text(), nullable=True),
        sa.Column("recorded_by", sa.String(length=26), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_surgery_item_counts"),
        sa.CheckConstraint(
            "kind IN ('INSTRUMENT', 'SPONGE', 'NEEDLE')",
            name="ck_surgery_item_counts_kind",
        ),
        sa.CheckConstraint(
            "initial_count >= 0 AND final_count >= 0",
            name="ck_surgery_item_counts_counts_positive",
        ),
        sa.ForeignKeyConstraint(
            ["procedure_id"],
            ["surgical_procedures.id"],
            name="fk_surgery_item_counts_procedure_id_surgical_procedures",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["recorded_by"],
            ["users.id"],
            name="fk_surgery_item_counts_recorded_by_users",
            ondelete="RESTRICT",
        ),
    )
    op.create_index(
        "ix_surgery_item_counts_procedure",
        "surgery_item_counts",
        ["procedure_id", "created_at"],
    )

    with op.batch_alter_table("surgical_procedures") as batch:
        batch.add_column(sa.Column("premedication_enc", sa.Text(), nullable=True))
        batch.add_column(sa.Column("induction_enc", sa.Text(), nullable=True))
        batch.add_column(sa.Column("maintenance_enc", sa.Text(), nullable=True))
        batch.add_column(sa.Column("emergence_enc", sa.Text(), nullable=True))
        batch.add_column(sa.Column("airway_enc", sa.Text(), nullable=True))
        batch.add_column(sa.Column("monitoring_enc", sa.Text(), nullable=True))
        batch.add_column(sa.Column("findings_enc", sa.Text(), nullable=True))
        batch.add_column(sa.Column("closure_enc", sa.Text(), nullable=True))
        batch.add_column(sa.Column("team_enc", sa.Text(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("surgical_procedures") as batch:
        for column in (
            "team_enc",
            "closure_enc",
            "findings_enc",
            "monitoring_enc",
            "airway_enc",
            "emergence_enc",
            "maintenance_enc",
            "induction_enc",
            "premedication_enc",
        ):
            batch.drop_column(column)
    for table, index in (
        ("surgery_item_counts", "ix_surgery_item_counts_procedure"),
        ("surgery_materials", "ix_surgery_materials_procedure"),
        ("surgery_fluids", "ix_surgery_fluids_procedure"),
        ("surgery_medications", "ix_surgery_medications_procedure"),
        ("surgery_observations", "ix_surgery_observations_procedure"),
    ):
        op.drop_index(index, table_name=table)
        op.drop_table(table)
    op.drop_table("bulletin_posts")
    op.drop_index("ix_chat_messages_created", table_name="chat_messages")
    op.drop_table("chat_messages")
    op.drop_table("user_dashboard_preferences")
    op.drop_index("ix_clinical_scores_admission", table_name="clinical_scores")
    op.drop_table("clinical_scores")
    op.drop_index("ix_fluid_balances_admission", table_name="fluid_balances")
    op.drop_table("fluid_balances")
    op.drop_index(
        "ix_therapy_administrations_prescription", table_name="therapy_administrations"
    )
    op.drop_table("therapy_administrations")
    op.drop_index("ix_therapy_prescriptions_admission", table_name="therapy_prescriptions")
    op.drop_table("therapy_prescriptions")
    op.drop_index(
        "ix_admission_consultations_admission", table_name="admission_consultations"
    )
    op.drop_table("admission_consultations")
