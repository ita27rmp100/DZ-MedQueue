"""Consultation day schemas matching the frontend contract (camelCase JSON)."""

from __future__ import annotations

import uuid
from datetime import date, datetime

from pydantic import BaseModel, Field

from app.schemas.auth import CamelModel

DAY_LABELS = {
    "PLANIFIEE": "Journée planifiée",
    "OUVERTE": "Journée en cours",
    "FERMEE": "Journée clôturée",
}


def day_label(status: str) -> str:
    """Derived display label, never stored in the database."""
    return DAY_LABELS.get(status, "")


class DayCreate(BaseModel):
    """Single-word field needs no alias generator (avoids FastAPI/Pydantic warnings)."""

    date: date


class DayStats(CamelModel):
    total: int = Field(default=0, ge=0)
    waiting: int = Field(default=0, ge=0)
    called: int = Field(default=0, ge=0)
    in_consultation: int = Field(default=0, ge=0)
    completed: int = Field(default=0, ge=0)
    absent: int = Field(default=0, ge=0)


class DayPublic(CamelModel):
    id: uuid.UUID
    date: date
    status: str
    opened_at: datetime | None = None
    closed_at: datetime | None = None
    opened_by: uuid.UUID | None = None
    label: str
    stats: DayStats = Field(default_factory=DayStats)
