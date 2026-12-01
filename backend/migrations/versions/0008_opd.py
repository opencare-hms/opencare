# SPDX-License-Identifier: AGPL-3.0-or-later
"""0008_opd — ambulatorio, agenda, coda, visite e prescrizioni.

Revision ID: 0008_opd
Revises: 0007_bureaucracy
Create Date: 2026-11-26
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from opencare.db.types import EncryptedString

revision: str = "0008_opd"
down_revision: str | None = "0007_bureaucracy"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "clinics",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("department_id", sa.String(length=26), nullable=True),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("name_key", sa.String(length=160), nullable=False),
        sa.Column("specialty", sa.String(length=80), nullable=True),
        sa.Column("slot_minutes", sa.Integer(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("slot_minutes >= 5", name=op.f("ck_clinics_slot_minutes_positive")),
        sa.ForeignKeyConstraint(
            ["department_id"],
            ["departments.id"],
            name=op.f("fk_clinics_department_id_departments"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_clinics")),
        sa.UniqueConstraint("code", name="uq_clinics_code"),
    )

    op.create_table(
        "appointment_slots",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("clinic_id", sa.String(length=26), nullable=False),
        sa.Column("clinician_id", sa.String(length=26), nullable=True),
        sa.Column("starts_at", sa.DateTime(), nullable=False),
        sa.Column("ends_at", sa.DateTime(), nullable=False),
        sa.Column("status", sa.String(length=12), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "status IN ('FREE', 'BOOKED', 'BLOCKED', 'CANCELLED')",
            name=op.f("ck_appointment_slots_status"),
        ),
        sa.CheckConstraint("ends_at > starts_at", name=op.f("ck_appointment_slots_slot_order")),
        sa.ForeignKeyConstraint(
            ["clinic_id"],
            ["clinics.id"],
            name=op.f("fk_appointment_slots_clinic_id_clinics"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["clinician_id"],
            ["users.id"],
            name=op.f("fk_appointment_slots_clinician_id_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_appointment_slots")),
        sa.UniqueConstraint(
            "clinic_id", "clinician_id", "starts_at", name="uq_appointment_slots_time"
        ),
    )
    with op.batch_alter_table("appointment_slots", schema=None) as batch_op:
        batch_op.create_index(
            "ix_appointment_slots_agenda", ["clinic_id", "starts_at"], unique=False
        )

    op.create_table(
        "appointments",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("slot_id", sa.String(length=26), nullable=False),
        sa.Column("patient_id", sa.String(length=26), nullable=False),
        sa.Column("clinic_id", sa.String(length=26), nullable=False),
        sa.Column("clinician_id", sa.String(length=26), nullable=True),
        sa.Column("reason_enc", EncryptedString(), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("booker_id", sa.String(length=26), nullable=False),
        sa.Column("from_er", sa.Boolean(), nullable=False),
        sa.Column("encounter_id", sa.String(length=26), nullable=True),
        sa.Column("follow_up_of_visit_id", sa.String(length=26), nullable=True),
        sa.Column("cancellation_reason_enc", EncryptedString(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "status IN ('SCHEDULED', 'CHECKED_IN', 'IN_PROGRESS', 'COMPLETED', "
            "'CANCELLED', 'NO_SHOW')",
            name=op.f("ck_appointments_status"),
        ),
        sa.ForeignKeyConstraint(
            ["slot_id"],
            ["appointment_slots.id"],
            name=op.f("fk_appointments_slot_id_appointment_slots"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["patient_id"],
            ["patients.id"],
            name=op.f("fk_appointments_patient_id_patients"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["clinic_id"],
            ["clinics.id"],
            name=op.f("fk_appointments_clinic_id_clinics"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["clinician_id"],
            ["users.id"],
            name=op.f("fk_appointments_clinician_id_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["booker_id"],
            ["users.id"],
            name=op.f("fk_appointments_booker_id_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_appointments")),
        sa.UniqueConstraint("slot_id", name="uq_appointments_slot"),
    )
    with op.batch_alter_table("appointments", schema=None) as batch_op:
        batch_op.create_index(
            "ix_appointments_patient", ["patient_id", "created_at"], unique=False
        )
        batch_op.create_index(
            "ix_appointments_clinic", ["clinic_id", "created_at"], unique=False
        )

    op.create_table(
        "opd_visits",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("encounter_id", sa.String(length=26), nullable=False),
        sa.Column("appointment_id", sa.String(length=26), nullable=True),
        sa.Column("clinic_id", sa.String(length=26), nullable=False),
        sa.Column("anamnesis_enc", EncryptedString(), nullable=True),
        sa.Column("objective_exam_enc", EncryptedString(), nullable=True),
        sa.Column("diagnosis_enc", EncryptedString(), nullable=True),
        sa.Column("therapy_enc", EncryptedString(), nullable=True),
        sa.Column("follow_up_enc", EncryptedString(), nullable=True),
        sa.Column("started_at", sa.DateTime(), nullable=False),
        sa.Column("ended_at", sa.DateTime(), nullable=True),
        sa.Column("clinician_id", sa.String(length=26), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["encounter_id"],
            ["encounters.id"],
            name=op.f("fk_opd_visits_encounter_id_encounters"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["appointment_id"],
            ["appointments.id"],
            name=op.f("fk_opd_visits_appointment_id_appointments"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["clinic_id"],
            ["clinics.id"],
            name=op.f("fk_opd_visits_clinic_id_clinics"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["clinician_id"],
            ["users.id"],
            name=op.f("fk_opd_visits_clinician_id_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_opd_visits")),
        sa.UniqueConstraint("encounter_id", name="uq_opd_visits_encounter"),
        sa.UniqueConstraint("appointment_id", name="uq_opd_visits_appointment"),
    )
    with op.batch_alter_table("opd_visits", schema=None) as batch_op:
        batch_op.create_index(
            "ix_opd_visits_patient", ["clinic_id", "started_at"], unique=False
        )

    op.create_table(
        "queue_tickets",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("clinic_id", sa.String(length=26), nullable=False),
        sa.Column("patient_id", sa.String(length=26), nullable=False),
        sa.Column("appointment_id", sa.String(length=26), nullable=True),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("issued_at", sa.DateTime(), nullable=False),
        sa.Column("called_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "status IN ('WAITING', 'CALLED', 'IN_PROGRESS', 'DONE', 'CANCELLED')",
            name=op.f("ck_queue_tickets_status"),
        ),
        sa.CheckConstraint("number >= 1", name=op.f("ck_queue_tickets_number_positive")),
        sa.ForeignKeyConstraint(
            ["clinic_id"],
            ["clinics.id"],
            name=op.f("fk_queue_tickets_clinic_id_clinics"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["patient_id"],
            ["patients.id"],
            name=op.f("fk_queue_tickets_patient_id_patients"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["appointment_id"],
            ["appointments.id"],
            name=op.f("fk_queue_tickets_appointment_id_appointments"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_queue_tickets")),
    )
    with op.batch_alter_table("queue_tickets", schema=None) as batch_op:
        batch_op.create_index(
            "ix_queue_tickets_clinic", ["clinic_id", "issued_at"], unique=False
        )

    op.create_table(
        "prescriptions",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("opd_visit_id", sa.String(length=26), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("payload_json_enc", EncryptedString(), nullable=False),
        sa.Column("status", sa.String(length=12), nullable=False),
        sa.Column("issued_at", sa.DateTime(), nullable=False),
        sa.Column("issued_by", sa.String(length=26), nullable=False),
        sa.Column("document_id", sa.String(length=26), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "kind IN ('DRUG', 'EXAM', 'REFERRAL', 'CERTIFICATE')",
            name=op.f("ck_prescriptions_kind"),
        ),
        sa.CheckConstraint(
            "status IN ('ISSUED', 'CANCELLED')", name=op.f("ck_prescriptions_status")
        ),
        sa.ForeignKeyConstraint(
            ["opd_visit_id"],
            ["opd_visits.id"],
            name=op.f("fk_prescriptions_opd_visit_id_opd_visits"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["issued_by"],
            ["users.id"],
            name=op.f("fk_prescriptions_issued_by_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["clinical_documents.id"],
            name=op.f("fk_prescriptions_document_id_clinical_documents"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_prescriptions")),
    )
    with op.batch_alter_table("prescriptions", schema=None) as batch_op:
        batch_op.create_index(
            "ix_prescriptions_visit", ["opd_visit_id", "issued_at"], unique=False
        )


def downgrade() -> None:
    with op.batch_alter_table("prescriptions", schema=None) as batch_op:
        batch_op.drop_index("ix_prescriptions_visit")
    op.drop_table("prescriptions")
    with op.batch_alter_table("queue_tickets", schema=None) as batch_op:
        batch_op.drop_index("ix_queue_tickets_clinic")
    op.drop_table("queue_tickets")
    with op.batch_alter_table("opd_visits", schema=None) as batch_op:
        batch_op.drop_index("ix_opd_visits_patient")
    op.drop_table("opd_visits")
    with op.batch_alter_table("appointments", schema=None) as batch_op:
        batch_op.drop_index("ix_appointments_clinic")
        batch_op.drop_index("ix_appointments_patient")
    op.drop_table("appointments")
    with op.batch_alter_table("appointment_slots", schema=None) as batch_op:
        batch_op.drop_index("ix_appointment_slots_agenda")
    op.drop_table("appointment_slots")
    op.drop_table("clinics")
