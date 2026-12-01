# SPDX-License-Identifier: AGPL-3.0-or-later
"""0009_lab — laboratorio, richieste di esame, risultati e diagnostica per immagini.

Revision ID: 0009_lab
Revises: 0008_opd
Create Date: 2026-11-26
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from opencare.db.types import EncryptedString

revision: str = "0009_lab"
down_revision: str | None = "0008_opd"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "lab_tests",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("name_key", sa.String(length=160), nullable=False),
        sa.Column("specimen", sa.String(length=48), nullable=True),
        sa.Column("unit", sa.String(length=24), nullable=True),
        sa.Column("result_type", sa.String(length=12), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "result_type IN ('NUMERIC', 'TEXT', 'BOOLEAN')",
            name=op.f("ck_lab_tests_result_type"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_lab_tests")),
        sa.UniqueConstraint("code", name="uq_lab_tests_code"),
    )

    op.create_table(
        "lab_reference_ranges",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("lab_test_id", sa.String(length=26), nullable=False),
        sa.Column("sex", sa.String(length=1), nullable=True),
        sa.Column("age_min", sa.Integer(), nullable=True),
        sa.Column("age_max", sa.Integer(), nullable=True),
        sa.Column("low", sa.Numeric(precision=12, scale=4), nullable=True),
        sa.Column("high", sa.Numeric(precision=12, scale=4), nullable=True),
        sa.Column("critical_low", sa.Numeric(precision=12, scale=4), nullable=True),
        sa.Column("critical_high", sa.Numeric(precision=12, scale=4), nullable=True),
        sa.Column("unit", sa.String(length=24), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "age_min IS NULL OR age_min >= 0",
            name=op.f("ck_lab_reference_ranges_age_min_positive"),
        ),
        sa.CheckConstraint(
            "age_max IS NULL OR age_min IS NULL OR age_max >= age_min",
            name=op.f("ck_lab_reference_ranges_age_order"),
        ),
        sa.ForeignKeyConstraint(
            ["lab_test_id"],
            ["lab_tests.id"],
            name=op.f("fk_lab_reference_ranges_lab_test_id_lab_tests"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_lab_reference_ranges")),
    )
    with op.batch_alter_table("lab_reference_ranges", schema=None) as batch_op:
        batch_op.create_index(
            "ix_lab_reference_ranges_test", ["lab_test_id", "sex"], unique=False
        )

    op.create_table(
        "service_requests",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("encounter_id", sa.String(length=26), nullable=True),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("priority", sa.String(length=12), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("requested_by", sa.String(length=26), nullable=False),
        sa.Column("requested_at", sa.DateTime(), nullable=False),
        sa.Column("clinical_question_enc", EncryptedString(), nullable=True),
        sa.Column("er_access_id", sa.String(length=26), nullable=True),
        sa.Column("triage_priority", sa.Integer(), nullable=True),
        sa.Column("cancellation_reason_enc", EncryptedString(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "kind IN ('LAB', 'IMAGING', 'CONSULTATION', 'PROCEDURE')",
            name=op.f("ck_service_requests_kind"),
        ),
        sa.CheckConstraint(
            "priority IN ('ROUTINE', 'URGENT', 'STAT')",
            name=op.f("ck_service_requests_priority"),
        ),
        sa.CheckConstraint(
            "status IN ('REQUESTED', 'ACCEPTED', 'COLLECTED', 'IN_PROGRESS', "
            "'RESULTED', 'VALIDATED', 'DELIVERED', 'CANCELLED')",
            name=op.f("ck_service_requests_status"),
        ),
        sa.ForeignKeyConstraint(
            ["encounter_id"],
            ["encounters.id"],
            name=op.f("fk_service_requests_encounter_id_encounters"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["er_access_id"],
            ["er_accesses.id"],
            name=op.f("fk_service_requests_er_access_id_er_accesses"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["requested_by"],
            ["users.id"],
            name=op.f("fk_service_requests_requested_by_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_service_requests")),
    )
    with op.batch_alter_table("service_requests", schema=None) as batch_op:
        batch_op.create_index(
            "ix_service_requests_worklist",
            ["status", "priority", "requested_at"],
            unique=False,
        )
        batch_op.create_index(
            "ix_service_requests_encounter",
            ["encounter_id", "requested_at"],
            unique=False,
        )

    op.create_table(
        "service_request_items",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("request_id", sa.String(length=26), nullable=False),
        sa.Column("lab_test_id", sa.String(length=26), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("specimen_barcode", sa.String(length=48), nullable=True),
        sa.Column("collected_at", sa.DateTime(), nullable=True),
        sa.Column("collected_by", sa.String(length=26), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "status IN ('REQUESTED', 'ACCEPTED', 'COLLECTED', 'IN_PROGRESS', "
            "'RESULTED', 'VALIDATED', 'DELIVERED', 'CANCELLED')",
            name=op.f("ck_service_request_items_status"),
        ),
        sa.ForeignKeyConstraint(
            ["request_id"],
            ["service_requests.id"],
            name=op.f("fk_service_request_items_request_id_service_requests"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["lab_test_id"],
            ["lab_tests.id"],
            name=op.f("fk_service_request_items_lab_test_id_lab_tests"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["collected_by"],
            ["users.id"],
            name=op.f("fk_service_request_items_collected_by_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_service_request_items")),
    )
    with op.batch_alter_table("service_request_items", schema=None) as batch_op:
        batch_op.create_index(
            "ix_service_request_items_request", ["request_id"], unique=False
        )

    op.create_table(
        "lab_results",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("request_item_id", sa.String(length=26), nullable=False),
        sa.Column("value_numeric", sa.Numeric(precision=14, scale=4), nullable=True),
        sa.Column("value_text_enc", EncryptedString(), nullable=True),
        sa.Column("unit", sa.String(length=24), nullable=True),
        sa.Column("flag", sa.String(length=16), nullable=False),
        sa.Column("reference_snapshot", sa.Text(), nullable=True),
        sa.Column("resulted_at", sa.DateTime(), nullable=False),
        sa.Column("entered_by", sa.String(length=26), nullable=False),
        sa.Column("validated_by", sa.String(length=26), nullable=True),
        sa.Column("validated_at", sa.DateTime(), nullable=True),
        sa.Column("report_version_id", sa.String(length=26), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "flag IN ('NORMAL', 'LOW', 'HIGH', 'CRITICAL_LOW', 'CRITICAL_HIGH')",
            name=op.f("ck_lab_results_flag"),
        ),
        sa.ForeignKeyConstraint(
            ["request_item_id"],
            ["service_request_items.id"],
            name=op.f("fk_lab_results_request_item_id_service_request_items"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["entered_by"],
            ["users.id"],
            name=op.f("fk_lab_results_entered_by_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["validated_by"],
            ["users.id"],
            name=op.f("fk_lab_results_validated_by_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_lab_results")),
        sa.UniqueConstraint("request_item_id", name="uq_lab_results_item"),
    )
    with op.batch_alter_table("lab_results", schema=None) as batch_op:
        batch_op.create_index("ix_lab_results_time", ["resulted_at"], unique=False)

    op.create_table(
        "imaging_studies",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("encounter_id", sa.String(length=26), nullable=False),
        sa.Column("modality", sa.String(length=12), nullable=False),
        sa.Column("body_part", sa.String(length=120), nullable=False),
        sa.Column("performed_at", sa.DateTime(), nullable=False),
        sa.Column("technician_id", sa.String(length=26), nullable=True),
        sa.Column("report_id", sa.String(length=26), nullable=True),
        sa.Column("storage_path", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "modality IN ('RX', 'CT', 'MR', 'US', 'MAMMO', 'OTHER')",
            name=op.f("ck_imaging_studies_modality"),
        ),
        sa.ForeignKeyConstraint(
            ["encounter_id"],
            ["encounters.id"],
            name=op.f("fk_imaging_studies_encounter_id_encounters"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["technician_id"],
            ["users.id"],
            name=op.f("fk_imaging_studies_technician_id_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["report_id"],
            ["reports.id"],
            name=op.f("fk_imaging_studies_report_id_reports"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_imaging_studies")),
    )
    with op.batch_alter_table("imaging_studies", schema=None) as batch_op:
        batch_op.create_index(
            "ix_imaging_studies_encounter", ["encounter_id", "performed_at"], unique=False
        )

    op.create_table(
        "imaging_attachments",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("study_id", sa.String(length=26), nullable=False),
        sa.Column("storage_path", sa.String(length=255), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("media_type", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("created_by", sa.String(length=26), nullable=False),
        sa.ForeignKeyConstraint(
            ["study_id"],
            ["imaging_studies.id"],
            name=op.f("fk_imaging_attachments_study_id_imaging_studies"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name=op.f("fk_imaging_attachments_created_by_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_imaging_attachments")),
    )
    with op.batch_alter_table("imaging_attachments", schema=None) as batch_op:
        batch_op.create_index(
            "ix_imaging_attachments_study", ["study_id"], unique=False
        )


def downgrade() -> None:
    with op.batch_alter_table("imaging_attachments", schema=None) as batch_op:
        batch_op.drop_index("ix_imaging_attachments_study")
    op.drop_table("imaging_attachments")
    with op.batch_alter_table("imaging_studies", schema=None) as batch_op:
        batch_op.drop_index("ix_imaging_studies_encounter")
    op.drop_table("imaging_studies")
    with op.batch_alter_table("lab_results", schema=None) as batch_op:
        batch_op.drop_index("ix_lab_results_time")
    op.drop_table("lab_results")
    with op.batch_alter_table("service_request_items", schema=None) as batch_op:
        batch_op.drop_index("ix_service_request_items_request")
    op.drop_table("service_request_items")
    with op.batch_alter_table("service_requests", schema=None) as batch_op:
        batch_op.drop_index("ix_service_requests_encounter")
        batch_op.drop_index("ix_service_requests_worklist")
    op.drop_table("service_requests")
    with op.batch_alter_table("lab_reference_ranges", schema=None) as batch_op:
        batch_op.drop_index("ix_lab_reference_ranges_test")
    op.drop_table("lab_reference_ranges")
    op.drop_table("lab_tests")
