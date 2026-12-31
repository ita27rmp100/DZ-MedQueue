"""Consultation day lifecycle business logic; owns the transaction boundary."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.domain.ticket_state_machine import (
    ALLOWED_TRANSITIONS,
    TIMESTAMP_FIELD_FOR_TARGET,
)
from app.models import ConsultationDay, User
from app.repositories import consultation_day_repository as day_repo
from app.schemas.consultation_day import DayCreate, DayPublic, DayStats, day_label

DATE_CONFLICT_CONSTRAINT = "uq_day_date"
OPEN_DAY_CONFLICT_CONSTRAINT = "uq_one_open_day"
DAY_ALREADY_EXISTS_DETAIL = "DAY_ALREADY_EXISTS"
DAY_ALREADY_OPEN_DETAIL = "DAY_ALREADY_OPEN"
DAY_CLOSED_DETAIL = "DAY_CLOSED"
DAY_NOT_OPEN_DETAIL = "DAY_NOT_OPEN"
DAY_HAS_CONSULTATION_IN_PROGRESS_DETAIL = "DAY_HAS_CONSULTATION_IN_PROGRESS"
NOT_FOUND_DETAIL = "NOT_FOUND"


def _is_constraint_conflict(exc: IntegrityError, constraint: str) -> bool:
    """Only the named uniqueness constraint maps to 409; others propagate."""
    diag = getattr(exc.orig, "diag", None)
    name = getattr(diag, "constraint_name", None)
    if isinstance(name, str):
        return name == constraint
    return constraint in str(exc.orig)


def _to_public(day: ConsultationDay, stats: DayStats) -> DayPublic:
    return DayPublic(
        id=day.id,
        date=day.date,
        status=day.status,
        opened_at=day.opened_at,
        closed_at=day.closed_at,
        opened_by=day.opened_by,
        label=day_label(day.status),
        stats=stats,
    )


def list_days(session: Session, viewer: User) -> list[DayPublic]:
    """All days ordered by descending date, with stats scoped to `viewer`."""
    days = day_repo.list_ordered(session)
    stats_by_day = day_repo.get_stats_by_days(
        session, day_ids=[day.id for day in days], viewer=viewer
    )
    return [_to_public(day, stats_by_day[day.id]) for day in days]


def create_day(payload: DayCreate, session: Session, actor: User) -> DayPublic:
    """Create a PLANIFIEE day for a free date; opened_by stays NULL until open."""
    if day_repo.get_by_date(session, payload.date) is not None:
        raise AppError(409, DAY_ALREADY_EXISTS_DETAIL)

    day = ConsultationDay(date=payload.date, status="PLANIFIEE")
    try:
        day_repo.add(session, day)
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        if _is_constraint_conflict(exc, DATE_CONFLICT_CONSTRAINT):
            raise AppError(409, DAY_ALREADY_EXISTS_DETAIL) from exc
        raise
    except Exception:
        session.rollback()
        raise

    stats = day_repo.get_stats_by_day(session, day_id=day.id, viewer=actor)
    return _to_public(day, stats)


def open_day(day_id: uuid.UUID, session: Session, actor: User) -> DayPublic:
    """Transition PLANIFIEE -> OUVERTE with a lock and a single-open-day guard."""
    try:
        day = day_repo.get_by_id_for_update(session, day_id)
        if day is None:
            raise AppError(404, NOT_FOUND_DETAIL)
        if day.status == "OUVERTE":
            raise AppError(409, DAY_ALREADY_OPEN_DETAIL)
        if day.status != "PLANIFIEE":
            raise AppError(409, DAY_CLOSED_DETAIL)
        if day_repo.get_open_day(session) is not None:
            raise AppError(409, DAY_ALREADY_OPEN_DETAIL)

        day.status = "OUVERTE"
        day.opened_at = datetime.now(UTC)
        day.opened_by = actor.id
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        if _is_constraint_conflict(exc, OPEN_DAY_CONFLICT_CONSTRAINT):
            raise AppError(409, DAY_ALREADY_OPEN_DETAIL) from exc
        raise
    except Exception:
        session.rollback()
        raise

    stats = day_repo.get_stats_by_day(session, day_id=day.id, viewer=actor)
    return _to_public(day, stats)


def close_day(day_id: uuid.UUID, session: Session, actor: User) -> DayPublic:
    """Transition OUVERTE -> FERMEE definitively (no reopening).

    On close, waiting/called tickets become ABSENT in the same locked
    transaction; a day with an in-progress consultation is refused.
    """
    try:
        day = day_repo.get_by_id_for_update(session, day_id)
        if day is None:
            raise AppError(404, NOT_FOUND_DETAIL)
        if day.status != "OUVERTE":
            raise AppError(409, DAY_NOT_OPEN_DETAIL)
        if day_repo.has_in_progress_consultation(session, day.id):
            raise AppError(409, DAY_HAS_CONSULTATION_IN_PROGRESS_DETAIL)

        # Sources derived from the state machine (no duplicated rule): statuses that
        # can transition to ABSENT become ABSENT at close, with the ABSENT timestamp.
        absent_timestamp_field = TIMESTAMP_FIELD_FOR_TARGET["ABSENT"]
        absent_sources = tuple(
            status
            for status, targets in ALLOWED_TRANSITIONS.items()
            if "ABSENT" in targets
        )
        now = datetime.now(UTC)
        day_repo.mark_waiting_called_absent(
            session,
            day.id,
            at=now,
            timestamp_field=absent_timestamp_field,
            statuses=absent_sources,
        )

        day.status = "FERMEE"
        day.closed_at = now
        session.commit()
    except Exception:
        session.rollback()
        raise

    stats = day_repo.get_stats_by_day(session, day_id=day.id, viewer=actor)
    return _to_public(day, stats)
