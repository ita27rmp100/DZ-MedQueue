"""Ticket read queries (no commit: the service owns the transaction boundary)."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import Select, false, func, select
from sqlalchemy.orm import Session

from app.models import ConsultationDay, Doctor, Patient, Specialty, Ticket, User


@dataclass(frozen=True, slots=True)
class TicketRow:
    """Ticket plus joined display fields; built from a single SELECT."""

    ticket: Ticket
    patient_name: str
    patient_phone: str
    doctor_name: str
    room: str
    specialty_name_fr: str
    specialty_name_ar: str


def _ticket_select() -> Select[tuple[Ticket, str, str, str, str, str, str]]:
    return (
        select(
            Ticket,
            Patient.full_name,
            Patient.phone,
            Doctor.full_name,
            Doctor.room,
            Specialty.name_fr,
            Specialty.name_ar,
        )
        .join(Patient, Ticket.patient_id == Patient.id)
        .join(Doctor, Ticket.doctor_id == Doctor.id)
        .join(Specialty, Ticket.specialty_id == Specialty.id)
    )


def _rows(
    result: Sequence[tuple[Ticket, str, str, str, str, str, str]],
) -> list[TicketRow]:
    return [
        TicketRow(
            ticket=ticket,
            patient_name=patient_name,
            patient_phone=patient_phone,
            doctor_name=doctor_name,
            room=room,
            specialty_name_fr=name_fr,
            specialty_name_ar=name_ar,
        )
        for (
            ticket,
            patient_name,
            patient_phone,
            doctor_name,
            room,
            name_fr,
            name_ar,
        ) in result
    ]


def get_open_day(session: Session) -> ConsultationDay | None:
    return session.scalar(
        select(ConsultationDay).where(ConsultationDay.status == "OUVERTE")
    )


def get_open_day_for_update(session: Session) -> ConsultationDay | None:
    """Lock the open day row to serialize sequence allocation."""
    return session.scalar(
        select(ConsultationDay)
        .where(ConsultationDay.status == "OUVERTE")
        .with_for_update()
    )


def get_day_by_id(session: Session, day_id: uuid.UUID) -> ConsultationDay | None:
    return session.get(ConsultationDay, day_id)


def list_days_ordered(session: Session) -> list[ConsultationDay]:
    return list(
        session.scalars(
            select(ConsultationDay).order_by(ConsultationDay.date.desc())
        ).all()
    )


def list_specialties(session: Session) -> list[Specialty]:
    return list(session.scalars(select(Specialty).order_by(Specialty.code.asc())).all())


def list_doctors(session: Session) -> list[Doctor]:
    return list(session.scalars(select(Doctor).order_by(Doctor.full_name.asc())).all())


def list_patients(session: Session) -> list[Patient]:
    return list(
        session.scalars(select(Patient).order_by(Patient.full_name.asc())).all()
    )


def get_doctor_by_id(session: Session, doctor_id: uuid.UUID) -> Doctor | None:
    return session.get(Doctor, doctor_id)


def get_patient_by_id(session: Session, patient_id: uuid.UUID) -> Patient | None:
    return session.get(Patient, patient_id)


def get_max_sequence_global(session: Session) -> int:
    """Global max sequence across all tickets (all days)."""
    value = session.scalar(select(func.max(Ticket.sequence)))
    return int(value or 0)


def has_active_ticket_for_patient_day(
    session: Session, *, day_id: uuid.UUID, patient_id: uuid.UUID
) -> bool:
    stmt = select(Ticket.id).where(
        Ticket.day_id == day_id,
        Ticket.patient_id == patient_id,
        Ticket.status.in_(("EN_ATTENTE", "APPELE", "EN_CONSULTATION")),
    )
    return session.scalar(stmt) is not None


def add_ticket(session: Session, ticket: Ticket) -> Ticket:
    session.add(ticket)
    return ticket


def list_tickets_for_day(session: Session, day_id: uuid.UUID) -> list[TicketRow]:
    """Full queue for one day (all doctors/statuses), with joins (no N+1)."""
    statement = (
        _ticket_select()
        .where(Ticket.day_id == day_id)
        .order_by(Ticket.created_at.asc(), Ticket.sequence.asc())
    )
    return _rows(session.execute(statement).all())


def list_tickets_for_days(
    session: Session, day_ids: Sequence[uuid.UUID]
) -> list[TicketRow]:
    """Full queues for several days (used for patientsAhead on history)."""
    if not day_ids:
        return []
    statement = (
        _ticket_select()
        .where(Ticket.day_id.in_(day_ids))
        .order_by(Ticket.created_at.asc(), Ticket.sequence.asc())
    )
    return _rows(session.execute(statement).all())


def list_patient_tickets_all_days(
    session: Session, patient_id: uuid.UUID
) -> list[TicketRow]:
    """All tickets for one patient across all days (history), with joins."""
    statement = (
        _ticket_select()
        .where(Ticket.patient_id == patient_id)
        .order_by(Ticket.created_at.desc(), Ticket.sequence.desc())
    )
    return _rows(session.execute(statement).all())


def get_ticket_row_by_id(session: Session, ticket_id: uuid.UUID) -> TicketRow | None:
    statement = _ticket_select().where(Ticket.id == ticket_id)
    result = session.execute(statement).first()
    if result is None:
        return None
    return _rows([result])[0]


def get_ticket_day_id(session: Session, ticket_id: uuid.UUID) -> uuid.UUID | None:
    """Lightweight existence/day lookup (no full ticket object loaded)."""
    return session.scalar(select(Ticket.day_id).where(Ticket.id == ticket_id))


def get_ticket_by_id_for_update(
    session: Session, ticket_id: uuid.UUID
) -> Ticket | None:
    """Lock the ticket row (refreshing state if already in identity map)."""
    return session.scalar(
        select(Ticket)
        .where(Ticket.id == ticket_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )


def has_active_consultation_for_doctor(
    session: Session,
    *,
    day_id: uuid.UUID,
    doctor_id: uuid.UUID,
    exclude_ticket_id: uuid.UUID | None = None,
) -> bool:
    stmt = select(Ticket.id).where(
        Ticket.day_id == day_id,
        Ticket.doctor_id == doctor_id,
        Ticket.status == "EN_CONSULTATION",
    )
    if exclude_ticket_id is not None:
        stmt = stmt.where(Ticket.id != exclude_ticket_id)
    return session.scalar(stmt) is not None


def is_visible_to(ticket: Ticket, viewer: User) -> bool:
    """Role visibility rule (fail closed when the role FK is missing)."""
    if viewer.role == "SECRETARY":
        return True
    if viewer.role == "DOCTOR":
        return viewer.doctor_id is not None and ticket.doctor_id == viewer.doctor_id
    if viewer.role == "PATIENT":
        return viewer.patient_id is not None and ticket.patient_id == viewer.patient_id
    return False


def visible_role_filter(viewer: User):
    """SQL predicate for visibility (used when we can filter in SQL)."""
    if viewer.role == "SECRETARY":
        return None
    if viewer.role == "DOCTOR":
        if viewer.doctor_id is None:
            return false()
        return Ticket.doctor_id == viewer.doctor_id
    if viewer.role == "PATIENT":
        if viewer.patient_id is None:
            return false()
        return Ticket.patient_id == viewer.patient_id
    return false()
