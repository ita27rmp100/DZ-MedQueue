"""Initial DZ-MedQueue schema.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-05-10 00:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0001_initial_schema"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "patients",
        sa.Column(
            "id",
            sa.Uuid(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column(
            "phone",
            sa.String(length=32),
            server_default=sa.text("''"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_patients")),
    )

    op.create_table(
        "specialties",
        sa.Column(
            "id",
            sa.Uuid(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("code", sa.String(length=16), nullable=False),
        sa.Column("name_fr", sa.String(length=120), nullable=False),
        sa.Column("name_ar", sa.String(length=120), nullable=False),
        sa.Column("default_reason", sa.String(length=20), nullable=False),
        sa.Column("default_duration_minutes", sa.SmallInteger(), nullable=False),
        sa.CheckConstraint(
            "default_reason IN ('CONTROLE', 'CONSULTATION')",
            name=op.f("ck_specialties_default_reason_valid"),
        ),
        sa.CheckConstraint(
            "default_duration_minutes > 0",
            name=op.f("ck_specialties_default_duration_positive"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_specialties")),
        sa.UniqueConstraint("code", name="uq_specialty_code"),
    )

    op.create_table(
        "doctors",
        sa.Column(
            "id",
            sa.Uuid(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("specialty_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column(
            "room",
            sa.String(length=60),
            server_default=sa.text("''"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["specialty_id"],
            ["specialties.id"],
            name=op.f("fk_doctors_specialty_id_specialties"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_doctors")),
    )
    op.create_index("idx_doctors_specialty", "doctors", ["specialty_id"], unique=False)

    op.create_table(
        "users",
        sa.Column(
            "id",
            sa.Uuid(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("patient_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("doctor_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "role IN ('PATIENT', 'SECRETARY', 'DOCTOR')",
            name=op.f("ck_users_role_valid"),
        ),
        sa.CheckConstraint(
            "(role = 'PATIENT' AND patient_id IS NOT NULL AND doctor_id IS NULL) "
            "OR (role = 'DOCTOR' AND doctor_id IS NOT NULL AND patient_id IS NULL) "
            "OR (role = 'SECRETARY' AND patient_id IS NULL AND doctor_id IS NULL)",
            name=op.f("ck_users_role_fk_consistent"),
        ),
        sa.ForeignKeyConstraint(
            ["doctor_id"],
            ["doctors.id"],
            name=op.f("fk_users_doctor_id_doctors"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["patient_id"],
            ["patients.id"],
            name=op.f("fk_users_patient_id_patients"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
    )
    op.create_index(
        "uq_users_email_lower",
        "users",
        [sa.text("lower(email)")],
        unique=True,
    )
    op.create_index(
        "uq_user_patient",
        "users",
        ["patient_id"],
        unique=True,
        postgresql_where=sa.text("patient_id IS NOT NULL"),
    )
    op.create_index(
        "uq_user_doctor",
        "users",
        ["doctor_id"],
        unique=True,
        postgresql_where=sa.text("doctor_id IS NOT NULL"),
    )

    op.create_table(
        "consultation_days",
        sa.Column(
            "id",
            sa.Uuid(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'PLANIFIEE'"),
            nullable=False,
        ),
        sa.Column("opened_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("opened_by", sa.Uuid(as_uuid=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('PLANIFIEE', 'OUVERTE', 'FERMEE')",
            name=op.f("ck_consultation_days_status_valid"),
        ),
        sa.CheckConstraint(
            "(status = 'PLANIFIEE' AND opened_at IS NULL AND closed_at IS NULL) "
            "OR (status = 'OUVERTE' AND opened_at IS NOT NULL AND closed_at IS NULL) "
            "OR (status = 'FERMEE' AND opened_at IS NOT NULL "
            "AND closed_at IS NOT NULL)",
            name=op.f("ck_consultation_days_lifecycle_consistent"),
        ),
        sa.ForeignKeyConstraint(
            ["opened_by"],
            ["users.id"],
            name=op.f("fk_consultation_days_opened_by_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_consultation_days")),
        sa.UniqueConstraint("date", name="uq_day_date"),
    )
    op.create_index(
        "uq_one_open_day",
        "consultation_days",
        [sa.text("(true)")],
        unique=True,
        postgresql_where=sa.text("status = 'OUVERTE'"),
    )
    op.create_index(
        "idx_days_opened_by", "consultation_days", ["opened_by"], unique=False
    )

    op.create_table(
        "tickets",
        sa.Column(
            "id",
            sa.Uuid(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column(
            "number",
            sa.String(length=16),
            sa.Computed("'MQ-' || sequence::text", persisted=True),
            nullable=False,
        ),
        sa.Column("day_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("patient_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("doctor_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("specialty_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("reason_key", sa.String(length=20), nullable=False),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'EN_ATTENTE'"),
            nullable=False,
        ),
        sa.Column(
            "is_emergency",
            sa.Boolean(),
            sa.Computed("reason_key = 'URGENCE'", persisted=True),
            nullable=False,
        ),
        sa.Column(
            "delay_minutes",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("called_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("consultation_started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("absence_marked_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("sequence > 0", name=op.f("ck_tickets_sequence_positive")),
        sa.CheckConstraint(
            "delay_minutes BETWEEN 0 AND 120",
            name=op.f("ck_tickets_delay_range"),
        ),
        sa.CheckConstraint(
            "status IN ('EN_ATTENTE', 'APPELE', 'EN_CONSULTATION', "
            "'TERMINE', 'ABSENT')",
            name=op.f("ck_tickets_status_valid"),
        ),
        sa.CheckConstraint(
            "reason_key IN ('CONTROLE', 'CONSULTATION', 'URGENCE')",
            name=op.f("ck_tickets_reason_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["day_id"],
            ["consultation_days.id"],
            name=op.f("fk_tickets_day_id_consultation_days"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["doctor_id"],
            ["doctors.id"],
            name=op.f("fk_tickets_doctor_id_doctors"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["patient_id"],
            ["patients.id"],
            name=op.f("fk_tickets_patient_id_patients"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["specialty_id"],
            ["specialties.id"],
            name=op.f("fk_tickets_specialty_id_specialties"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tickets")),
        sa.UniqueConstraint("day_id", "sequence", name="uq_ticket_day_sequence"),
    )
    op.create_index(
        "idx_tickets_queue",
        "tickets",
        [
            "day_id",
            "doctor_id",
            "status",
            sa.text("is_emergency DESC"),
            "created_at",
            "sequence",
        ],
        unique=False,
    )
    op.create_index(
        "idx_tickets_doctor",
        "tickets",
        ["doctor_id", "day_id", "status"],
        unique=False,
    )
    op.create_index(
        "idx_tickets_patient_created",
        "tickets",
        ["patient_id", sa.text("created_at DESC")],
        unique=False,
    )
    op.create_index(
        "uq_one_consultation",
        "tickets",
        ["day_id", "doctor_id"],
        unique=True,
        postgresql_where=sa.text("status = 'EN_CONSULTATION'"),
    )
    op.create_index(
        "uq_active_patient_ticket",
        "tickets",
        ["day_id", "patient_id"],
        unique=True,
        postgresql_where=sa.text(
            "status IN ('EN_ATTENTE', 'APPELE', 'EN_CONSULTATION')"
        ),
    )
    op.create_index("idx_tickets_specialty", "tickets", ["specialty_id"], unique=False)


def downgrade() -> None:
    op.drop_index("idx_tickets_specialty", table_name="tickets")
    op.drop_index(
        "uq_active_patient_ticket",
        table_name="tickets",
        postgresql_where=sa.text(
            "status IN ('EN_ATTENTE', 'APPELE', 'EN_CONSULTATION')"
        ),
    )
    op.drop_index(
        "uq_one_consultation",
        table_name="tickets",
        postgresql_where=sa.text("status = 'EN_CONSULTATION'"),
    )
    op.drop_index("idx_tickets_patient_created", table_name="tickets")
    op.drop_index("idx_tickets_doctor", table_name="tickets")
    op.drop_index("idx_tickets_queue", table_name="tickets")
    op.drop_table("tickets")

    op.drop_index("idx_days_opened_by", table_name="consultation_days")
    op.drop_index(
        "uq_one_open_day",
        table_name="consultation_days",
        postgresql_where=sa.text("status = 'OUVERTE'"),
    )
    op.drop_table("consultation_days")

    op.drop_index(
        "uq_user_doctor",
        table_name="users",
        postgresql_where=sa.text("doctor_id IS NOT NULL"),
    )
    op.drop_index(
        "uq_user_patient",
        table_name="users",
        postgresql_where=sa.text("patient_id IS NOT NULL"),
    )
    op.drop_index("uq_users_email_lower", table_name="users")
    op.drop_table("users")

    op.drop_index("idx_doctors_specialty", table_name="doctors")
    op.drop_table("doctors")

    op.drop_table("specialties")
    op.drop_table("patients")
