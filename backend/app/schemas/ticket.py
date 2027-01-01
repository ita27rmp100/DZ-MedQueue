"""Ticket and bootstrap schemas matching the frontend contract."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.auth import CamelModel
from app.schemas.consultation_day import DayPublic, DayStats


class ClinicPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    address: str
    phone: str


class SpecialtyPublic(CamelModel):
    id: uuid.UUID
    code: str
    name_fr: str
    name_ar: str
    default_reason: str
    default_duration_minutes: int


class DoctorPublic(CamelModel):
    id: uuid.UUID
    full_name: str
    specialty_id: uuid.UUID
    room: str


class PatientPublic(CamelModel):
    id: uuid.UUID
    full_name: str
    phone: str


class TicketPublic(CamelModel):
    id: uuid.UUID
    number: str
    day_id: uuid.UUID
    patient_id: uuid.UUID
    doctor_id: uuid.UUID
    specialty_id: uuid.UUID
    reason_key: str
    status: str
    is_emergency: bool
    delay_minutes: int
    created_at: datetime
    called_at: datetime | None = None
    consultation_started_at: datetime | None = None
    completed_at: datetime | None = None
    absence_marked_at: datetime | None = None
    sequence: int

    # Enriched display fields (joined server-side, no N+1).
    patient_name: str
    patient_phone: str
    doctor_name: str
    room: str
    specialty_name_fr: str
    specialty_name_ar: str

    # Estimation fields (stable shape; #24 fills cascade values).
    estimated_duration_minutes: int
    estimated_at: datetime | None = None
    estimated_wait_minutes: int | None = None
    patients_ahead: int | None = None
    queue_progress: int | None = None


class TicketListResponse(BaseModel):
    """Top-level keys are snake_case as required by the frontend contract."""

    tickets: list[TicketPublic]
    stats: DayStats
    server_time: datetime


class BootstrapResponse(BaseModel):
    """Top-level keys are snake_case as required by the frontend contract."""

    clinic: ClinicPublic
    specialties: list[SpecialtyPublic]
    doctors: list[DoctorPublic]
    patients: list[PatientPublic]
    days: list[DayPublic]
    active_day_id: uuid.UUID | None
    tickets: list[TicketPublic]
    server_time: datetime


class TicketCreate(CamelModel):
    """Payload for POST /tickets. specialtyId is accepted but ignored."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    doctor_id: uuid.UUID
    reason_key: Literal["CONTROLE", "CONSULTATION", "URGENCE"]
    patient_id: uuid.UUID | None = None
    specialty_id: uuid.UUID | None = None  # accepted from frontend, ignored by service


class TicketCreateResponse(BaseModel):
    """Top-level keys match frontend contract: {ticket, tickets}."""

    ticket: TicketPublic
    tickets: list[TicketPublic]


class TicketStatusUpdate(CamelModel):
    status: Literal["APPELE", "EN_CONSULTATION", "TERMINE", "ABSENT"]


class TicketDelayUpdate(BaseModel):
    """Body for PATCH /tickets/{id}/delay (snake_case, total replacement)."""

    model_config = ConfigDict(extra="forbid")

    delay_minutes: int = Field(ge=0, le=120)


class TicketMutationResponse(BaseModel):
    """Top-level keys match frontend contract: {ticket, tickets}."""

    ticket: TicketPublic
    tickets: list[TicketPublic]
