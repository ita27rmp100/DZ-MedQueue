"""Doctor clinical profile, distinct from the User login account."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Index, String, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import Uuid

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.specialty import Specialty
    from app.models.ticket import Ticket
    from app.models.user import User


class Doctor(Base):
    __tablename__ = "doctors"
    __table_args__ = (Index("idx_doctors_specialty", "specialty_id"),)

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    specialty_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("specialties.id", ondelete="RESTRICT"),
        nullable=False,
    )
    room: Mapped[str] = mapped_column(
        String(60), nullable=False, default="", server_default=text("''")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    specialty: Mapped[Specialty] = relationship(back_populates="doctors")
    user: Mapped[User | None] = relationship(
        back_populates="doctor", uselist=False, passive_deletes="all"
    )
    tickets: Mapped[list[Ticket]] = relationship(
        back_populates="doctor", passive_deletes="all"
    )
