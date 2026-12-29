"""Medical specialty imported from the normalized CSV seed."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, SmallInteger, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import Uuid

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.doctor import Doctor
    from app.models.ticket import Ticket


class Specialty(Base):
    __tablename__ = "specialties"
    __table_args__ = (
        CheckConstraint(
            "default_reason IN ('CONTROLE', 'CONSULTATION')",
            name="default_reason_valid",
        ),
        CheckConstraint(
            "default_duration_minutes > 0", name="default_duration_positive"
        ),
        UniqueConstraint("code", name="uq_specialty_code"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    code: Mapped[str] = mapped_column(String(16), nullable=False)
    name_fr: Mapped[str] = mapped_column(String(120), nullable=False)
    name_ar: Mapped[str] = mapped_column(String(120), nullable=False)
    default_reason: Mapped[str] = mapped_column(String(20), nullable=False)
    default_duration_minutes: Mapped[int] = mapped_column(SmallInteger, nullable=False)

    doctors: Mapped[list[Doctor]] = relationship(
        back_populates="specialty", passive_deletes="all"
    )
    tickets: Mapped[list[Ticket]] = relationship(
        back_populates="specialty", passive_deletes="all"
    )
