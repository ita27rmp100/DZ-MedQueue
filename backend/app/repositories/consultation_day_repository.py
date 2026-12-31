"""Consultation day queries (no commit: the service owns the transaction)."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import date, datetime
from typing import Any

from sqlalchemy import Select, false, func, select, update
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


def get_stats_by_days(
    session: Session, *, day_ids: Sequence[uuid.UUID], viewer: User
) -> dict[uuid.UUID, DayStats]:
    """Role-scoped stats for several days in a single grouped query (no N+1)."""
    if not day_ids:
        return {}
    statement = _scope_by_viewer(
        select(Ticket.day_id, Ticket.status, func.count(Ticket.id))
        .where(Ticket.day_id.in_(day_ids))
        .group_by(Ticket.day_id, Ticket.status),
        viewer,
    )
    counts_by_day: dict[uuid.UUID, dict[str, int]] = {
        day_id: dict.fromkeys(STATUS_TO_STAT_FIELD.values(), 0) for day_id in day_ids
    }
    for day_id, status, count in session.execute(statement).all():
        field = STATUS_TO_STAT_FIELD.get(status)
        if field is not None and day_id in counts_by_day:
            counts_by_day[day_id][field] = int(count)
    return {
        day_id: DayStats(total=sum(counts.values()), **counts)
        for day_id, counts in counts_by_day.items()
    }


def has_in_progress_consultation(session: Session, day_id: uuid.UUID) -> bool:
    """True when at least one ticket is EN_CONSULTATION for the day (bounded)."""
    stmt = (
        select(Ticket.id)
        .where(Ticket.day_id == day_id, Ticket.status == "EN_CONSULTATION")
        .limit(1)
    )
    return session.scalar(stmt) is not None


def mark_waiting_called_absent(
    session: Session,
    day_id: uuid.UUID,
    *,
    at: datetime,
    timestamp_field: str,
    statuses: Sequence[str],
) -> int:
    """Bulk-mark selected ticket statuses as ABSENT (no per-ticket query)."""
    if not statuses:
        return 0
    stmt = (
        update(Ticket)
        .where(Ticket.day_id == day_id, Ticket.status.in_(statuses))
        .values(status="ABSENT", **{timestamp_field: at})
    )
    result = session.execute(stmt)
    return int(getattr(result, "rowcount", 0) or 0)
