# SPDX-License-Identifier: AGPL-3.0-or-later
"""0013_radiology — reparto di radiologia: catalogo, richieste, studi, referti.

Il percorso è separato in tre tabelle per mantenere tracciabili prescrizione,
esecuzione tecnica e refertazione: una richiesta può essere annullata prima
dell'esame, un esame può restare senza referto (backlog) e un referto può
essere integrato con un addendum senza riscrivere la firma.

Revision ID: 0013_radiology
Revises: 0012_billing
Create Date: 2026-11-28
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from opencare.db.types import EncryptedString

revision: str = "0013_radiology"
down_revision: str | None = "0012_billing"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

MODALITIES = "modality IN ('RX', 'CT', 'MR', 'US', 'MAMMO', 'OTHER')"
PRIORITIES = "priority IN ('ROUTINE', 'URGENT', 'STAT')"
REQUEST_STATUSES = (
    "status IN ('REQUESTED', 'SCHEDULED', 'ARRIVED', 'IN_PROGRESS', "
    "'COMPLETED', 'REPORTED', 'CANCELLED', 'REJECTED')"
)
STUDY_STATUSES = "status IN ('ACQUIRED', 'REPORTED')"
REPORT_STATUSES = "status IN ('DRAFT', 'FINAL')"


def upgrade() -> None:
    op.create_table(
        "radiology_exams",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("modality", sa.String(length=12), nullable=False),
        sa.Column("body_part", sa.String(length=120), nullable=False),
        sa.Column("contrast_required", sa.Boolean(), nullable=False),
        sa.Column("duration_minutes", sa.Integer(), nullable=False),
        sa.Column(
            "preparation_enc",
            EncryptedString(aad="radiology_exams.preparation"),
            nullable=True,
        ),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_radiology_exams")),
        sa.UniqueConstraint("code", name="uq_radiology_exams_code"),
        sa.CheckConstraint(MODALITIES, name="modality"),
    )
    op.create_index(
        "ix_radiology_exams_modality",
        "radiology_exams",
        ["modality", "active"],
        unique=False,
    )

    op.create_table(
        "radiology_requests",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("patient_id", sa.String(length=26), nullable=False),
        sa.Column("encounter_id", sa.String(length=26), nullable=True),
        sa.Column("er_access_id", sa.String(length=26), nullable=True),
        sa.Column("exam_id", sa.String(length=26), nullable=False),
        sa.Column("priority", sa.String(length=12), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column(
            "clinical_question_enc",
            EncryptedString(aad="radiology_requests.clinical_question"),
            nullable=True,
        ),
        sa.Column("requested_by", sa.String(length=26), nullable=False),
        sa.Column("requested_at", sa.DateTime(), nullable=False),
        sa.Column("scheduled_at", sa.DateTime(), nullable=True),
        sa.Column("room_id", sa.String(length=26), nullable=True),
        sa.Column(
            "cancelled_reason_enc",
            EncryptedString(aad="radiology_requests.cancelled_reason"),
            nullable=True,
        ),
        sa.Column(
            "notes_enc",
            EncryptedString(aad="radiology_requests.notes"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_radiology_requests")),
        sa.ForeignKeyConstraint(
            ["patient_id"],
            ["patients.id"],
            name=op.f("fk_radiology_requests_patient_id_patients"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["encounter_id"],
            ["encounters.id"],
            name=op.f("fk_radiology_requests_encounter_id_encounters"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["er_access_id"],
            ["er_accesses.id"],
            name=op.f("fk_radiology_requests_er_access_id_er_accesses"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["exam_id"],
            ["radiology_exams.id"],
            name=op.f("fk_radiology_requests_exam_id_radiology_exams"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["requested_by"],
            ["users.id"],
            name=op.f("fk_radiology_requests_requested_by_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["room_id"],
            ["rooms.id"],
            name=op.f("fk_radiology_requests_room_id_rooms"),
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(PRIORITIES, name=op.f("ck_radiology_requests_priority")),
        sa.CheckConstraint(REQUEST_STATUSES, name=op.f("ck_radiology_requests_status")),
    )
    op.create_index(
        "ix_radiology_requests_patient",
        "radiology_requests",
        ["patient_id", "requested_at"],
        unique=False,
    )
    op.create_index(
        "ix_radiology_requests_queue",
        "radiology_requests",
        ["status", "priority", "requested_at"],
        unique=False,
    )
    op.create_index(
        "ix_radiology_requests_encounter",
        "radiology_requests",
        ["encounter_id"],
        unique=False,
    )
    op.create_index(
        "ix_radiology_requests_er",
        "radiology_requests",
        ["er_access_id"],
        unique=False,
    )

    op.create_table(
        "radiology_studies",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("request_id", sa.String(length=26), nullable=False),
        sa.Column("accession_number", sa.String(length=48), nullable=False),
        sa.Column("modality", sa.String(length=12), nullable=False),
        sa.Column("body_part", sa.String(length=120), nullable=False),
        sa.Column("performed_at", sa.DateTime(), nullable=False),
        sa.Column("technologist_id", sa.String(length=26), nullable=True),
        sa.Column("room_id", sa.String(length=26), nullable=True),
        sa.Column("equipment", sa.String(length=80), nullable=True),
        sa.Column("contrast_used", sa.Boolean(), nullable=False),
        sa.Column("contrast_agent", sa.String(length=80), nullable=True),
        sa.Column("images_count", sa.Integer(), nullable=True),
        sa.Column("dose_dlp", sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column(
            "notes_enc",
            EncryptedString(aad="radiology_studies.notes"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_radiology_studies")),
        sa.ForeignKeyConstraint(
            ["request_id"],
            ["radiology_requests.id"],
            name=op.f("fk_radiology_studies_request_id_radiology_requests"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["technologist_id"],
            ["users.id"],
            name=op.f("fk_radiology_studies_technologist_id_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["room_id"],
            ["rooms.id"],
            name=op.f("fk_radiology_studies_room_id_rooms"),
            ondelete="SET NULL",
        ),
        sa.UniqueConstraint("request_id", name="uq_radiology_studies_request"),
        sa.UniqueConstraint("accession_number", name="uq_radiology_studies_accession"),
        sa.CheckConstraint(STUDY_STATUSES, name=op.f("ck_radiology_studies_status")),
    )
    op.create_index(
        "ix_radiology_studies_performed",
        "radiology_studies",
        ["performed_at"],
        unique=False,
    )
    op.create_index(
        "ix_radiology_studies_room",
        "radiology_studies",
        ["room_id", "performed_at"],
        unique=False,
    )

    op.create_table(
        "radiology_reports",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("study_id", sa.String(length=26), nullable=False),
        sa.Column("radiologist_id", sa.String(length=26), nullable=False),
        sa.Column(
            "technique_enc",
            EncryptedString(aad="radiology_reports.technique"),
            nullable=True,
        ),
        sa.Column(
            "findings_enc",
            EncryptedString(aad="radiology_reports.findings"),
            nullable=True,
        ),
        sa.Column(
            "impression_enc",
            EncryptedString(aad="radiology_reports.impression"),
            nullable=True,
        ),
        sa.Column(
            "recommendation_enc",
            EncryptedString(aad="radiology_reports.recommendation"),
            nullable=True,
        ),
        sa.Column(
            "comparison_enc",
            EncryptedString(aad="radiology_reports.comparison"),
            nullable=True,
        ),
        sa.Column("critical_finding", sa.Boolean(), nullable=False),
        sa.Column("critical_notified_at", sa.DateTime(), nullable=True),
        sa.Column(
            "critical_notified_to_enc",
            EncryptedString(aad="radiology_reports.critical_notified_to"),
            nullable=True,
        ),
        sa.Column(
            "addendum_enc",
            EncryptedString(aad="radiology_reports.addendum"),
            nullable=True,
        ),
        sa.Column("status", sa.String(length=12), nullable=False),
        sa.Column("signed_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_radiology_reports")),
        sa.ForeignKeyConstraint(
            ["study_id"],
            ["radiology_studies.id"],
            name=op.f("fk_radiology_reports_study_id_radiology_studies"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["radiologist_id"],
            ["users.id"],
            name=op.f("fk_radiology_reports_radiologist_id_users"),
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint("study_id", name="uq_radiology_reports_study"),
        sa.CheckConstraint(REPORT_STATUSES, name=op.f("ck_radiology_reports_status")),
        sa.CheckConstraint(
            "status <> 'FINAL' OR signed_at IS NOT NULL",
            name=op.f("ck_radiology_reports_final_needs_signature"),
        ),
    )
    op.create_index(
        "ix_radiology_reports_radiologist",
        "radiology_reports",
        ["radiologist_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_radiology_reports_critical",
        "radiology_reports",
        ["critical_finding", "status"],
        unique=False,
    )


def downgrade() -> None:
    for index_name in (
        "ix_radiology_reports_critical",
        "ix_radiology_reports_radiologist",
    ):
        op.drop_index(index_name, table_name="radiology_reports")
    op.drop_table("radiology_reports")

    for index_name in (
        "ix_radiology_studies_room",
        "ix_radiology_studies_performed",
    ):
        op.drop_index(index_name, table_name="radiology_studies")
    op.drop_table("radiology_studies")

    for index_name in (
        "ix_radiology_requests_er",
        "ix_radiology_requests_encounter",
        "ix_radiology_requests_queue",
        "ix_radiology_requests_patient",
    ):
        op.drop_index(index_name, table_name="radiology_requests")
    op.drop_table("radiology_requests")

    op.drop_index("ix_radiology_exams_modality", table_name="radiology_exams")
    op.drop_table("radiology_exams")
