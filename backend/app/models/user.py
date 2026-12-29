"""Authentication account with role and optional Patient/Doctor link."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import Uuid

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.consultation_day import ConsultationDay
    from app.models.doctor import Doctor
    from app.models.patient import Patient


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "role IN ('PATIENT', 'SECRETARY', 'DOCTOR')", name="role_valid"
        ),
        CheckConstraint(
            "(role = 'PATIENT' AND patient_id IS NOT NULL AND doctor_id IS NULL) "
            "OR (role = 'DOCTOR' AND doctor_id IS NOT NULL AND patient_id IS NULL) "
            "OR (role = 'SECRETARY' AND patient_id IS NULL AND doctor_id IS NULL)",
            name="role_fk_consistent",
        ),
        Index("uq_users_email_lower", text("lower(email)"), unique=True),
        Index(
            "uq_user_patient",
            "patient_id",
            unique=True,
            postgresql_where=text("patient_id IS NOT NULL"),
        ),
        Index(
            "uq_user_doctor",
            "doctor_id",
            unique=True,
            postgresql_where=text("doctor_id IS NOT NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    patient_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("patients.id", ondelete="RESTRICT"),
        nullable=True,
    )
    doctor_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("doctors.id", ondelete="RESTRICT"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    patient: Mapped[Patient | None] = relationship(back_populates="user", uselist=False)
    doctor: Mapped[Doctor | None] = relationship(back_populates="user", uselist=False)
    opened_days: Mapped[list[ConsultationDay]] = relationship(
        back_populates="opened_by_user", passive_deletes="all"
    )
