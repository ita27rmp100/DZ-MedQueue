"""Consultation day queries (no commit: the service owns the transaction)."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any

from sqlalchemy import Select, false, func, select
from sqlalchemy.orm import Session

from app.models import ConsultationDay, Ticket, User
from app.schemas.consultation_day import DayStats

STATUS_TO_STAT_FIELD = {
    "EN_ATTENTE": "waiting",
    "APPELE": "called",
    "EN_CONSULTATION": "in_consultation",
    "TERMINE": "completed",
    "ABSENT": "absent",
}


def get_by_id(session: Session, day_id: uuid.UUID) -> ConsultationDay | None:
    return session.get(ConsultationDay, day_id)


def get_by_id_for_update(session: Session, day_id: uuid.UUID) -> ConsultationDay | None:
    return session.scalar(
        select(ConsultationDay).where(ConsultationDay.id == day_id).with_for_update()
    )


def get_by_date(session: Session, day_date: date) -> ConsultationDay | None:
    return session.scalar(
        select(ConsultationDay).where(ConsultationDay.date == day_date)
    )


def get_open_day(session: Session) -> ConsultationDay | None:
    return session.scalar(
        select(ConsultationDay).where(ConsultationDay.status == "OUVERTE")
    )


def list_ordered(session: Session) -> list[ConsultationDay]:
    statement = select(ConsultationDay).order_by(ConsultationDay.date.desc())
    return list(session.scalars(statement).all())


def add(session: Session, day: ConsultationDay) -> ConsultationDay:
    session.add(day)
    return day


def _scope_by_viewer(statement: Select[Any], viewer: User) -> Select[Any]:
    """Restrict ticket counts to what the caller's role is allowed to see."""
    if viewer.role == "SECRETARY":
        return statement
    if viewer.role == "DOCTOR":
        return statement.where(
            Ticket.doctor_id == viewer.doctor_id
            if viewer.doctor_id is not None
            else false()
        )
    if viewer.role == "PATIENT":
        return statement.where(
            Ticket.patient_id == viewer.patient_id
            if viewer.patient_id is not None
            else false()
        )
    return statement.where(false())


def get_stats_by_day(session: Session, *, day_id: uuid.UUID, viewer: User) -> DayStats:
    """One grouped query over tickets visible to `viewer`, without N+1."""
    statement = _scope_by_viewer(
        select(Ticket.status, func.count(Ticket.id))
        .where(Ticket.day_id == day_id)
        .group_by(Ticket.status),
        viewer,
    )
    counts = dict.fromkeys(STATUS_TO_STAT_FIELD.values(), 0)
    for status, count in session.execute(statement).all():
        field = STATUS_TO_STAT_FIELD.get(status)
        if field is not None:
            counts[field] = int(count)
    return DayStats(total=sum(counts.values()), **counts)
