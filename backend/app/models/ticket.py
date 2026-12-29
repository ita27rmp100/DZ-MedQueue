"""Queue ticket: per-doctor sequence, state timestamps and generated fields."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Computed,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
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
    from app.models.specialty import Specialty


class Ticket(Base):
    __tablename__ = "tickets"
    __table_args__ = (
        CheckConstraint("sequence > 0", name="sequence_positive"),
        CheckConstraint("delay_minutes BETWEEN 0 AND 120", name="delay_range"),
        CheckConstraint(
            "status IN ('EN_ATTENTE', 'APPELE', 'EN_CONSULTATION', "
            "'TERMINE', 'ABSENT')",
            name="status_valid",
        ),
        CheckConstraint(
            "reason_key IN ('CONTROLE', 'CONSULTATION', 'URGENCE')",
            name="reason_valid",
        ),
        UniqueConstraint("day_id", "sequence", name="uq_ticket_day_sequence"),
        Index(
            "idx_tickets_queue",
            "day_id",
            "doctor_id",
            "status",
            text("is_emergency DESC"),
            "created_at",
            "sequence",
        ),
        Index("idx_tickets_doctor", "doctor_id", "day_id", "status"),
        Index("idx_tickets_patient_created", "patient_id", text("created_at DESC")),
        Index(
            "uq_one_consultation",
            "day_id",
            "doctor_id",
            unique=True,
            postgresql_where=text("status = 'EN_CONSULTATION'"),
        ),
        Index(
            "uq_active_patient_ticket",
            "day_id",
            "patient_id",
            unique=True,
            postgresql_where=text(
                "status IN ('EN_ATTENTE', 'APPELE', 'EN_CONSULTATION')"
            ),
        ),
        Index("idx_tickets_specialty", "specialty_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    number: Mapped[str] = mapped_column(
        String(16), Computed("'MQ-' || sequence::text", persisted=True)
    )
    day_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("consultation_days.id", ondelete="RESTRICT"),
        nullable=False,
    )
    patient_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("patients.id", ondelete="RESTRICT"),
        nullable=False,
    )
    doctor_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("doctors.id", ondelete="RESTRICT"),
        nullable=False,
    )
    specialty_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("specialties.id", ondelete="RESTRICT"),
        nullable=False,
    )
    reason_key: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="EN_ATTENTE",
        server_default=text("'EN_ATTENTE'"),
    )
    is_emergency: Mapped[bool] = mapped_column(
        Boolean, Computed("reason_key = 'URGENCE'", persisted=True)
    )
    delay_minutes: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    called_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    consultation_started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    absence_marked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    day: Mapped[ConsultationDay] = relationship(back_populates="tickets")
    patient: Mapped[Patient] = relationship(back_populates="tickets")
    doctor: Mapped[Doctor] = relationship(back_populates="tickets")
    specialty: Mapped[Specialty] = relationship(back_populates="tickets")
