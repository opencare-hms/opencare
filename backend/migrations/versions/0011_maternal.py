# SPDX-License-Identifier: AGPL-3.0-or-later
"""0011_maternal — materno-infantile e vaccinazioni.

Revision ID: 0011_maternal
Revises: 0010_pharmacy
Create Date: 2026-11-26
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from opencare.db.types import EncryptedString

revision: str = "0011_maternal"
down_revision: str | None = "0010_pharmacy"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "pregnancies",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("patient_id", sa.String(length=26), nullable=False),
        sa.Column("lmp", sa.Date(), nullable=True),
        sa.Column("edd", sa.Date(), nullable=True),
        sa.Column("gravida", sa.Integer(), nullable=False),
        sa.Column("para", sa.Integer(), nullable=False),
        sa.Column("risk_level", sa.String(length=8), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("started_at", sa.DateTime(), nullable=False),
        sa.Column("closed_at", sa.DateTime(), nullable=True),
        sa.Column("notes_enc", EncryptedString(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "status IN ('ACTIVE', 'DELIVERED', 'MISCARRIAGE', 'TERMINATED', 'CLOSED')",
            name=op.f("ck_pregnancies_status"),
        ),
        sa.CheckConstraint(
            "risk_level IN ('LOW', 'MEDIUM', 'HIGH')",
            name=op.f("ck_pregnancies_risk_level"),
        ),
        sa.ForeignKeyConstraint(
            ["patient_id"],
            ["patients.id"],
            name=op.f("fk_pregnancies_patient_id_patients"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_pregnancies")),
    )
    with op.batch_alter_table("pregnancies", schema=None) as batch_op:
        batch_op.create_index(
            "ix_pregnancies_patient", ["patient_id", "started_at"], unique=False
        )

    op.create_table(
        "prenatal_visits",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("pregnancy_id", sa.String(length=26), nullable=False),
        sa.Column("visited_at", sa.DateTime(), nullable=False),
        sa.Column("weight_kg", sa.Numeric(precision=5, scale=1), nullable=True),
        sa.Column("pa_systolic", sa.Integer(), nullable=True),
        sa.Column("pa_diastolic", sa.Integer(), nullable=True),
        sa.Column("gestational_week", sa.Integer(), nullable=True),
        sa.Column("findings_enc", EncryptedString(), nullable=True),
        sa.Column("clinician_id", sa.String(length=26), nullable=False),
        sa.Column("encounter_id", sa.String(length=26), nullable=True),
        sa.CheckConstraint(
            "pa_systolic BETWEEN 40 AND 300",
            name=op.f("ck_prenatal_visits_pa_systolic_range"),
        ),
        sa.CheckConstraint(
            "pa_diastolic BETWEEN 20 AND 200",
            name=op.f("ck_prenatal_visits_pa_diastolic_range"),
        ),
        sa.ForeignKeyConstraint(
            ["pregnancy_id"],
            ["pregnancies.id"],
            name=op.f("fk_prenatal_visits_pregnancy_id_pregnancies"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["clinician_id"],
            ["users.id"],
            name=op.f("fk_prenatal_visits_clinician_id_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["encounter_id"],
            ["encounters.id"],
            name=op.f("fk_prenatal_visits_encounter_id_encounters"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_prenatal_visits")),
    )
    with op.batch_alter_table("prenatal_visits", schema=None) as batch_op:
        batch_op.create_index(
            "ix_prenatal_visits_pregnancy", ["pregnancy_id", "visited_at"], unique=False
        )

    op.create_table(
        "deliveries",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("pregnancy_id", sa.String(length=26), nullable=False),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("delivered_at", sa.DateTime(), nullable=False),
        sa.Column("mode", sa.String(length=12), nullable=False),
        sa.Column("gestational_week", sa.Integer(), nullable=True),
        sa.Column("complications_enc", EncryptedString(), nullable=True),
        sa.Column("midwife_id", sa.String(length=26), nullable=True),
        sa.Column("clinician_id", sa.String(length=26), nullable=True),
        sa.Column("admission_id", sa.String(length=26), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "mode IN ('VAGINAL', 'OPERATIVE', 'CESAREAN', 'OTHER')",
            name=op.f("ck_deliveries_mode"),
        ),
        sa.ForeignKeyConstraint(
            ["pregnancy_id"],
            ["pregnancies.id"],
            name=op.f("fk_deliveries_pregnancy_id_pregnancies"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["midwife_id"],
            ["users.id"],
            name=op.f("fk_deliveries_midwife_id_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["clinician_id"],
            ["users.id"],
            name=op.f("fk_deliveries_clinician_id_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["admission_id"],
            ["admissions.id"],
            name=op.f("fk_deliveries_admission_id_admissions"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_deliveries")),
        sa.UniqueConstraint("pregnancy_id", name="uq_deliveries_pregnancy"),
    )

    op.create_table(
        "newborns",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("delivery_id", sa.String(length=26), nullable=False),
        sa.Column("patient_id", sa.String(length=26), nullable=False),
        sa.Column("apgar_1", sa.Integer(), nullable=True),
        sa.Column("apgar_5", sa.Integer(), nullable=True),
        sa.Column("weight_g", sa.Integer(), nullable=True),
        sa.Column("length_cm", sa.Numeric(precision=4, scale=1), nullable=True),
        sa.Column("sex", sa.String(length=1), nullable=False),
        sa.Column("outcome", sa.String(length=12), nullable=False),
        sa.ForeignKeyConstraint(
            ["delivery_id"],
            ["deliveries.id"],
            name=op.f("fk_newborns_delivery_id_deliveries"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["patient_id"],
            ["patients.id"],
            name=op.f("fk_newborns_patient_id_patients"),
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "outcome IN ('ALIVE', 'STILLBIRTH', 'DECEASED')",
            name=op.f("ck_newborns_outcome"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_newborns")),
    )
    with op.batch_alter_table("newborns", schema=None) as batch_op:
        batch_op.create_index("ix_newborns_delivery", ["delivery_id"], unique=False)

    op.create_table(
        "vaccines",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("code", sa.String(length=24), nullable=False),
        sa.Column("name_key", sa.String(length=160), nullable=False),
        sa.Column("doses_required", sa.Integer(), nullable=False),
        sa.Column("interval_days", sa.Integer(), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_vaccines")),
        sa.UniqueConstraint("code", name="uq_vaccines_code"),
    )

    op.create_table(
        "vaccinations",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("patient_id", sa.String(length=26), nullable=False),
        sa.Column("vaccine_id", sa.String(length=26), nullable=False),
        sa.Column("dose_number", sa.Integer(), nullable=False),
        sa.Column("administered_on", sa.Date(), nullable=False),
        sa.Column("lot_number", sa.String(length=48), nullable=True),
        sa.Column("site", sa.String(length=48), nullable=True),
        sa.Column("administered_by", sa.String(length=26), nullable=False),
        sa.Column("encounter_id", sa.String(length=26), nullable=True),
        sa.Column("notes_enc", EncryptedString(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["patient_id"],
            ["patients.id"],
            name=op.f("fk_vaccinations_patient_id_patients"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["vaccine_id"],
            ["vaccines.id"],
            name=op.f("fk_vaccinations_vaccine_id_vaccines"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["administered_by"],
            ["users.id"],
            name=op.f("fk_vaccinations_administered_by_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["encounter_id"],
            ["encounters.id"],
            name=op.f("fk_vaccinations_encounter_id_encounters"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_vaccinations")),
        sa.UniqueConstraint(
            "patient_id", "vaccine_id", "dose_number", name="uq_vaccinations_dose"
        ),
    )
    with op.batch_alter_table("vaccinations", schema=None) as batch_op:
        batch_op.create_index(
            "ix_vaccinations_patient", ["patient_id", "administered_on"], unique=False
        )

    op.create_table(
        "vaccination_certificates",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("patient_id", sa.String(length=26), nullable=False),
        sa.Column("document_id", sa.String(length=26), nullable=True),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("issued_at", sa.DateTime(), nullable=False),
        sa.Column("issued_by", sa.String(length=26), nullable=False),
        sa.CheckConstraint(
            "kind IN ('VACCINATION', 'EXEMPTION', 'INTERNATIONAL')",
            name=op.f("ck_vaccination_certificates_kind"),
        ),
        sa.ForeignKeyConstraint(
            ["patient_id"],
            ["patients.id"],
            name=op.f("fk_vaccination_certificates_patient_id_patients"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["clinical_documents.id"],
            name=op.f("fk_vaccination_certificates_document_id_clinical_documents"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["issued_by"],
            ["users.id"],
            name=op.f("fk_vaccination_certificates_issued_by_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_vaccination_certificates")),
    )


def downgrade() -> None:
    op.drop_table("vaccination_certificates")
    with op.batch_alter_table("vaccinations", schema=None) as batch_op:
        batch_op.drop_index("ix_vaccinations_patient")
    op.drop_table("vaccinations")
    op.drop_table("vaccines")
    with op.batch_alter_table("newborns", schema=None) as batch_op:
        batch_op.drop_index("ix_newborns_delivery")
    op.drop_table("newborns")
    op.drop_table("deliveries")
    with op.batch_alter_table("prenatal_visits", schema=None) as batch_op:
        batch_op.drop_index("ix_prenatal_visits_pregnancy")
    op.drop_table("prenatal_visits")
    with op.batch_alter_table("pregnancies", schema=None) as batch_op:
        batch_op.drop_index("ix_pregnancies_patient")
    op.drop_table("pregnancies")
