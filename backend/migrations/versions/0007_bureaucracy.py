# SPDX-License-Identifier: AGPL-3.0-or-later
"""0007_bureaucracy — protocollo, flussi, notifiche, archivio e retention.

Il registro di protocollo è append-only (trigger). Gli scope di numerazione
comprendono certificati, verbali, SDO e PS.

Revision ID: 0007_bureaucracy
Revises: 0006_documents
Create Date: 2026-11-26
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from opencare.db.triggers import create_bureaucracy_triggers, drop_bureaucracy_triggers
from opencare.db.types import EncryptedString

revision: str = "0007_bureaucracy"
down_revision: str | None = "0006_documents"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "protocol_entries",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("scope", sa.String(length=16), nullable=False),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("formatted_number", sa.String(length=40), nullable=False),
        sa.Column("document_kind", sa.String(length=32), nullable=False),
        sa.Column("document_id", sa.String(length=26), nullable=True),
        sa.Column("patient_id", sa.String(length=26), nullable=True),
        sa.Column("registered_at", sa.DateTime(), nullable=False),
        sa.Column("registered_by", sa.String(length=26), nullable=False),
        sa.CheckConstraint("number >= 1", name=op.f("ck_protocol_entries_number_positive")),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["clinical_documents.id"],
            name=op.f("fk_protocol_entries_document_id_clinical_documents"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["patient_id"],
            ["patients.id"],
            name=op.f("fk_protocol_entries_patient_id_patients"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["registered_by"],
            ["users.id"],
            name=op.f("fk_protocol_entries_registered_by_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_protocol_entries")),
        sa.UniqueConstraint("formatted_number", name=op.f("uq_protocol_entries_formatted_number")),
        sa.UniqueConstraint("scope", "year", "number", name="uq_protocol_entries_number"),
    )
    with op.batch_alter_table("protocol_entries", schema=None) as batch_op:
        batch_op.create_index(
            "ix_protocol_entries_period", ["year", "scope", "registered_at"], unique=False
        )

    op.create_table(
        "flow_exports",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("flow_type", sa.String(length=24), nullable=False),
        sa.Column("period_start", sa.Date(), nullable=False),
        sa.Column("period_end", sa.Date(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("format", sa.String(length=8), nullable=False),
        sa.Column("file_path", sa.String(length=255), nullable=True),
        sa.Column("sha256", sa.String(length=64), nullable=True),
        sa.Column("records_count", sa.Integer(), nullable=False),
        sa.Column("errors_count", sa.Integer(), nullable=False),
        sa.Column("validated_at", sa.DateTime(), nullable=True),
        sa.Column("closed_at", sa.DateTime(), nullable=True),
        sa.Column("created_by", sa.String(length=26), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "flow_type IN ('SDO', 'ER_ACCESSI', 'VACCINAZIONI', 'MORBILITA')",
            name=op.f("ck_flow_exports_flow_type"),
        ),
        sa.CheckConstraint(
            "status IN ('DRAFT', 'VALIDATED', 'CLOSED')",
            name=op.f("ck_flow_exports_status"),
        ),
        sa.CheckConstraint("format IN ('CSV', 'XML')", name=op.f("ck_flow_exports_format")),
        sa.CheckConstraint("period_end >= period_start", name=op.f("ck_flow_exports_period_order")),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name=op.f("fk_flow_exports_created_by_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_flow_exports")),
    )
    with op.batch_alter_table("flow_exports", schema=None) as batch_op:
        batch_op.create_index(
            "ix_flow_exports_period", ["flow_type", "period_start"], unique=False
        )

    op.create_table(
        "flow_export_items",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("export_id", sa.String(length=26), nullable=False),
        sa.Column("record_type", sa.String(length=32), nullable=False),
        sa.Column("record_id", sa.String(length=26), nullable=False),
        sa.Column("payload_json", sa.Text(), nullable=False),
        sa.Column("valid", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(
            ["export_id"],
            ["flow_exports.id"],
            name=op.f("fk_flow_export_items_export_id_flow_exports"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_flow_export_items")),
    )
    with op.batch_alter_table("flow_export_items", schema=None) as batch_op:
        batch_op.create_index("ix_flow_export_items_export", ["export_id"], unique=False)

    op.create_table(
        "flow_issues",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("export_id", sa.String(length=26), nullable=False),
        sa.Column("record_id", sa.String(length=26), nullable=True),
        sa.Column("severity", sa.String(length=8), nullable=False),
        sa.Column("field", sa.String(length=64), nullable=True),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("detail", sa.String(length=255), nullable=True),
        sa.CheckConstraint(
            "severity IN ('ERROR', 'WARNING')", name=op.f("ck_flow_issues_severity")
        ),
        sa.ForeignKeyConstraint(
            ["export_id"],
            ["flow_exports.id"],
            name=op.f("fk_flow_issues_export_id_flow_exports"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_flow_issues")),
    )
    with op.batch_alter_table("flow_issues", schema=None) as batch_op:
        batch_op.create_index("ix_flow_issues_export", ["export_id", "severity"], unique=False)

    op.create_table(
        "mandatory_notifications",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("patient_id", sa.String(length=26), nullable=False),
        sa.Column("kind", sa.String(length=32), nullable=False),
        sa.Column("disease_code", sa.String(length=32), nullable=True),
        sa.Column("notified_at", sa.DateTime(), nullable=False),
        sa.Column("recipient", sa.String(length=160), nullable=False),
        sa.Column("document_id", sa.String(length=26), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("deadline_at", sa.DateTime(), nullable=True),
        sa.Column("notes_enc", EncryptedString(), nullable=True),
        sa.Column("created_by", sa.String(length=26), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "kind IN ('INFECTIOUS_DISEASE', 'INAIL', 'JUDICIAL', 'VIOLENCE', 'OTHER')",
            name=op.f("ck_mandatory_notifications_kind"),
        ),
        sa.CheckConstraint(
            "status IN ('DRAFT', 'SENT', 'ACKNOWLEDGED', 'CANCELLED')",
            name=op.f("ck_mandatory_notifications_status"),
        ),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["clinical_documents.id"],
            name=op.f("fk_mandatory_notifications_document_id_clinical_documents"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["patient_id"],
            ["patients.id"],
            name=op.f("fk_mandatory_notifications_patient_id_patients"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name=op.f("fk_mandatory_notifications_created_by_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_mandatory_notifications")),
    )
    with op.batch_alter_table("mandatory_notifications", schema=None) as batch_op:
        batch_op.create_index(
            "ix_mandatory_notifications_patient", ["patient_id", "notified_at"], unique=False
        )

    op.create_table(
        "compliance_deadlines",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("kind", sa.String(length=24), nullable=False),
        sa.Column("reference_id", sa.String(length=26), nullable=True),
        sa.Column("due_at", sa.DateTime(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("owner_id", sa.String(length=26), nullable=True),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
        sa.Column("notes_enc", EncryptedString(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "kind IN ('NOTIFICATION', 'KIT_CHECK', 'SDO', 'VACCINATION', 'OTHER')",
            name=op.f("ck_compliance_deadlines_kind"),
        ),
        sa.CheckConstraint(
            "status IN ('OPEN', 'DONE', 'CANCELLED')",
            name=op.f("ck_compliance_deadlines_status"),
        ),
        sa.ForeignKeyConstraint(
            ["owner_id"],
            ["users.id"],
            name=op.f("fk_compliance_deadlines_owner_id_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_compliance_deadlines")),
    )
    with op.batch_alter_table("compliance_deadlines", schema=None) as batch_op:
        batch_op.create_index(
            "ix_compliance_deadlines_due", ["status", "due_at"], unique=False
        )

    op.create_table(
        "retention_rules",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("category", sa.String(length=48), nullable=False),
        sa.Column("retention_years", sa.Integer(), nullable=False),
        sa.Column("disposal_action", sa.String(length=16), nullable=False),
        sa.Column("requires_approval", sa.Boolean(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "disposal_action IN ('DELETE', 'ANONYMIZE', 'REVIEW')",
            name=op.f("ck_retention_rules_disposal_action"),
        ),
        sa.CheckConstraint(
            "retention_years >= 1", name=op.f("ck_retention_rules_retention_positive")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_retention_rules")),
        sa.UniqueConstraint("category", name=op.f("uq_retention_rules_category")),
    )

    op.create_table(
        "archive_tags",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("label_key", sa.String(length=120), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_archive_tags")),
        sa.UniqueConstraint("code", name=op.f("uq_archive_tags_code")),
    )

    op.create_table(
        "archive_items",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("patient_id", sa.String(length=26), nullable=True),
        sa.Column("document_id", sa.String(length=26), nullable=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("category", sa.String(length=48), nullable=False),
        sa.Column("storage_path", sa.String(length=255), nullable=True),
        sa.Column("sha256", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("retain_until", sa.Date(), nullable=True),
        sa.Column("retention_rule_id", sa.String(length=26), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("notes_enc", EncryptedString(), nullable=True),
        sa.Column("created_by", sa.String(length=26), nullable=False),
        sa.CheckConstraint(
            "status IN ('ACTIVE', 'ARCHIVED', 'PENDING_DISPOSAL', 'DISPOSED')",
            name=op.f("ck_archive_items_status"),
        ),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["clinical_documents.id"],
            name=op.f("fk_archive_items_document_id_clinical_documents"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["patient_id"],
            ["patients.id"],
            name=op.f("fk_archive_items_patient_id_patients"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["retention_rule_id"],
            ["retention_rules.id"],
            name=op.f("fk_archive_items_retention_rule_id_retention_rules"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name=op.f("fk_archive_items_created_by_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_archive_items")),
    )
    with op.batch_alter_table("archive_items", schema=None) as batch_op:
        batch_op.create_index(
            "ix_archive_items_patient", ["patient_id", "created_at"], unique=False
        )
        batch_op.create_index(
            "ix_archive_items_retention", ["status", "retain_until"], unique=False
        )

    op.create_table(
        "archive_item_tags",
        sa.Column("archive_item_id", sa.String(length=26), nullable=False),
        sa.Column("tag_id", sa.String(length=26), nullable=False),
        sa.ForeignKeyConstraint(
            ["archive_item_id"],
            ["archive_items.id"],
            name=op.f("fk_archive_item_tags_archive_item_id_archive_items"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["tag_id"],
            ["archive_tags.id"],
            name=op.f("fk_archive_item_tags_tag_id_archive_tags"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "archive_item_id", "tag_id", name=op.f("pk_archive_item_tags")
        ),
    )

    with op.batch_alter_table("sequence_counters", schema=None) as batch_op:
        batch_op.drop_constraint("scope", type_="check")
        batch_op.create_check_constraint(
            "scope",
            "scope IN ('CHART', 'PROVISIONAL', 'ER_ACCESS', 'DOCUMENT', "
            "'CERT', 'VERB', 'SDO', 'PS')",
        )
    create_bureaucracy_triggers(op)


def downgrade() -> None:
    drop_bureaucracy_triggers(op)
    with op.batch_alter_table("sequence_counters", schema=None) as batch_op:
        batch_op.drop_constraint("scope", type_="check")
        batch_op.create_check_constraint(
            "scope", "scope IN ('CHART', 'PROVISIONAL', 'ER_ACCESS', 'DOCUMENT')"
        )
    op.drop_table("archive_item_tags")
    with op.batch_alter_table("archive_items", schema=None) as batch_op:
        batch_op.drop_index("ix_archive_items_retention")
        batch_op.drop_index("ix_archive_items_patient")
    op.drop_table("archive_items")
    op.drop_table("archive_tags")
    op.drop_table("retention_rules")
    with op.batch_alter_table("compliance_deadlines", schema=None) as batch_op:
        batch_op.drop_index("ix_compliance_deadlines_due")
    op.drop_table("compliance_deadlines")
    with op.batch_alter_table("mandatory_notifications", schema=None) as batch_op:
        batch_op.drop_index("ix_mandatory_notifications_patient")
    op.drop_table("mandatory_notifications")
    with op.batch_alter_table("flow_issues", schema=None) as batch_op:
        batch_op.drop_index("ix_flow_issues_export")
    op.drop_table("flow_issues")
    with op.batch_alter_table("flow_export_items", schema=None) as batch_op:
        batch_op.drop_index("ix_flow_export_items_export")
    op.drop_table("flow_export_items")
    with op.batch_alter_table("flow_exports", schema=None) as batch_op:
        batch_op.drop_index("ix_flow_exports_period")
    op.drop_table("flow_exports")
    with op.batch_alter_table("protocol_entries", schema=None) as batch_op:
        batch_op.drop_index("ix_protocol_entries_period")
    op.drop_table("protocol_entries")
