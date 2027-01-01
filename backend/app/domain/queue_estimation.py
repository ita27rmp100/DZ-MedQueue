"""Pure cascade estimation for queue wait times (no DB, no HTTP, no clock).

The caller injects ``now`` (UTC). Estimates are computed per (day_id, doctor_id)
over the full queue so a caller's visibility does not change the result.
"""

from __future__ import annotations

import math
import uuid
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta

from app.domain.ticket_position import (
    CALLED_STATUS,
    IN_CONSULTATION_STATUS,
    WAITING_STATUS,
    waiting_order_key,
)

# Standard durations (minutes) by reason key. Source of truth for #24.
DURATION_MINUTES_BY_REASON: dict[str, int] = {
    "CONTROLE": 10,
    "CONSULTATION": 20,
    "URGENCE": 10,
}
DEFAULT_DURATION_MINUTES = 10

TERMINAL_STATUSES = frozenset({"TERMINE", "ABSENT"})


@dataclass(frozen=True, slots=True)
class EstimatableTicket:
    """Minimal ticket projection needed for cascade estimation."""

    id: uuid.UUID
    day_id: uuid.UUID
    doctor_id: uuid.UUID
    status: str
    is_emergency: bool
    created_at: datetime
    sequence: int
    reason_key: str
    delay_minutes: int
    consultation_started_at: datetime | None
    called_at: datetime | None


@dataclass(frozen=True, slots=True)
class TicketEstimate:
    """Computed estimate for one ticket."""

    estimated_duration_minutes: int
    estimated_at: datetime | None
    estimated_wait_minutes: int | None
    queue_progress: int | None


def duration_for_reason(reason_key: str) -> int:
    return DURATION_MINUTES_BY_REASON.get(reason_key, DEFAULT_DURATION_MINUTES)


def _total_minutes(ticket: EstimatableTicket) -> int:
    # delay is a total (0..120) validated at write time; clamp defensively.
    delay = max(0, int(ticket.delay_minutes))
    return duration_for_reason(ticket.reason_key) + delay


def _ceil_minutes(delta: timedelta) -> int:
    seconds = delta.total_seconds()
    if seconds <= 0:
        return 0
    return int(math.ceil(seconds / 60))


def _called_order(ticket: EstimatableTicket) -> tuple[bool, datetime, datetime, int]:
    # called_at asc, nulls last; then created_at, sequence (defensive).
    missing_called_at = ticket.called_at is None
    called_at = ticket.called_at or ticket.created_at
    return (missing_called_at, called_at, ticket.created_at, ticket.sequence)


def _in_consultation_order(
    ticket: EstimatableTicket,
) -> tuple[bool, datetime, datetime, int]:
    # oldest consultation_started_at first; defensive nulls last.
    missing_started = ticket.consultation_started_at is None
    started_at = ticket.consultation_started_at or ticket.created_at
    return (missing_started, started_at, ticket.created_at, ticket.sequence)


def _static_progress(status: str) -> int | None:
    if status == "TERMINE":
        return 100
    if status in {CALLED_STATUS, IN_CONSULTATION_STATUS}:
        return 0
    # EN_ATTENTE and ABSENT
    return None


def _empty_estimate(ticket: EstimatableTicket) -> TicketEstimate:
    return TicketEstimate(
        estimated_duration_minutes=duration_for_reason(ticket.reason_key),
        estimated_at=None,
        estimated_wait_minutes=None,
        queue_progress=_static_progress(ticket.status),
    )


def compute_queue_estimates(
    tickets: Iterable[EstimatableTicket],
    *,
    now: datetime,
) -> dict[uuid.UUID, TicketEstimate]:
    """Return a cascade estimate per ticket id.

    - EN_CONSULTATION: start = consultation_started_at (real); wait = 0.
      Remaining = max(0, started_at + total - now). Missing start -> fallback
      to total (conservative). If several (defensive), the oldest consumes the
      remaining time and others are treated as called-after (conservative).
    - APPELE: start = cursor (estimated), wait = 0; consumes total.
    - EN_ATTENTE: start = cursor, wait = ceil minutes until start (>=0);
      consumes total. Ordered by urgency, created_at, sequence.
    - TERMINE / ABSENT: no estimate (None/None), progress 100/None.
    """

    items = list(tickets)
    by_queue: dict[tuple[uuid.UUID, uuid.UUID], list[EstimatableTicket]] = {}
    for ticket in items:
        by_queue.setdefault((ticket.day_id, ticket.doctor_id), []).append(ticket)

    result: dict[uuid.UUID, TicketEstimate] = {}
    for queue_tickets in by_queue.values():
        in_consultation = sorted(
            (t for t in queue_tickets if t.status == IN_CONSULTATION_STATUS),
            key=_in_consultation_order,
        )
        called = sorted(
            (t for t in queue_tickets if t.status == CALLED_STATUS),
            key=_called_order,
        )
        waiting = sorted(
            (t for t in queue_tickets if t.status == WAITING_STATUS),
            key=waiting_order_key,
        )

        cursor = now

        # In-progress consultation(s): consume remaining time.
        for index, ticket in enumerate(in_consultation):
            total = timedelta(minutes=_total_minutes(ticket))
            started_at = ticket.consultation_started_at
            if started_at is None:
                remaining = total
                estimated_start = now
            else:
                remaining = max(timedelta(0), (started_at + total) - now)
                estimated_start = started_at
            if index == 0:
                cursor = now + remaining
            else:
                # Defensive: should not happen (DB constraint). Treat as consuming
                # its remaining time after the first.
                cursor = cursor + remaining
            result[ticket.id] = TicketEstimate(
                estimated_duration_minutes=duration_for_reason(ticket.reason_key),
                estimated_at=estimated_start,
                estimated_wait_minutes=0,
                queue_progress=0,
            )

        # Called tickets: each consumes its total duration.
        for ticket in called:
            estimated_start = cursor
            cursor = cursor + timedelta(minutes=_total_minutes(ticket))
            result[ticket.id] = TicketEstimate(
                estimated_duration_minutes=duration_for_reason(ticket.reason_key),
                estimated_at=estimated_start,
                estimated_wait_minutes=0,
                queue_progress=0,
            )

        # Waiting tickets in priority order.
        for ticket in waiting:
            estimated_start = cursor
            wait_minutes = _ceil_minutes(estimated_start - now)
            cursor = cursor + timedelta(minutes=_total_minutes(ticket))
            result[ticket.id] = TicketEstimate(
                estimated_duration_minutes=duration_for_reason(ticket.reason_key),
                estimated_at=estimated_start,
                estimated_wait_minutes=wait_minutes,
                queue_progress=None,
            )

        # Terminal / unknown statuses.
        for ticket in queue_tickets:
            if ticket.id not in result:
                result[ticket.id] = _empty_estimate(ticket)

    return result
