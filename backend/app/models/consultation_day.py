"""Shared clinic consultation day and its lifecycle timestamps."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import Uuid

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.ticket import Ticket
    from app.models.user import User


class ConsultationDay(Base):
    __tablename__ = "consultation_days"
    __table_args__ = (
        CheckConstraint(
            "status IN ('PLANIFIEE', 'OUVERTE', 'FERMEE')", name="status_valid"
        ),
        CheckConstraint(
            "(status = 'PLANIFIEE' AND opened_at IS NULL AND closed_at IS NULL) "
            "OR (status = 'OUVERTE' AND opened_at IS NOT NULL AND closed_at IS NULL) "
            "OR (status = 'FERMEE' AND opened_at IS NOT NULL "
            "AND closed_at IS NOT NULL)",
            name="lifecycle_consistent",
        ),
        UniqueConstraint("date", name="uq_day_date"),
        Index(
            "uq_one_open_day",
            text("(true)"),
            unique=True,
            postgresql_where=text("status = 'OUVERTE'"),
        ),
        Index("idx_days_opened_by", "opened_by"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="PLANIFIEE",
        server_default=text("'PLANIFIEE'"),
    )
    opened_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    closed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    opened_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    opened_by_user: Mapped[User | None] = relationship(back_populates="opened_days")
    tickets: Mapped[list[Ticket]] = relationship(
        back_populates="day", passive_deletes="all"
    )
