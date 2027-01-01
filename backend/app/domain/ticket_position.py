"""Pure queue-position helpers (no database, no HTTP, no clock).

Used by #22 to expose patientsAhead, and reusable by #24 cascade estimation.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


class _QueueOrderFields(Protocol):
    is_emergency: bool
    created_at: datetime
    sequence: int


WAITING_STATUS = "EN_ATTENTE"
CALLED_STATUS = "APPELE"
IN_CONSULTATION_STATUS = "EN_CONSULTATION"


@dataclass(frozen=True, slots=True)
class QueueTicket:
    """Minimal ticket projection needed to compute queue positions."""

    id: uuid.UUID
    day_id: uuid.UUID
    doctor_id: uuid.UUID
    status: str
    is_emergency: bool
    created_at: datetime
    sequence: int


def waiting_order_key(
    ticket: _QueueOrderFields,
) -> tuple[bool, datetime, int]:
    """Sort key for the waiting queue (emergencies first, then arrival, then seq)."""

    # emergencies first (is_emergency True -> False sorts before True)
    return (not ticket.is_emergency, ticket.created_at, ticket.sequence)


def _waiting_order(ticket: QueueTicket) -> tuple[bool, datetime, int]:
    return waiting_order_key(ticket)


def compute_patients_ahead(
    tickets: Iterable[QueueTicket],
) -> dict[uuid.UUID, int | None]:
    """Return patientsAhead per ticket id, computed on the full queue.

    The position is computed per (day_id, doctor_id) over the complete queue,
    regardless of the caller's visibility. Only EN_ATTENTE tickets count as
    "ahead"; their rank is 0-based in the waiting order
    (is_emergency DESC, created_at ASC, sequence ASC).
    APPELE/EN_CONSULTATION -> 0. TERMINE/ABSENT -> None.
    """
    by_queue: dict[tuple[uuid.UUID, uuid.UUID], list[QueueTicket]] = {}
    for ticket in tickets:
        by_queue.setdefault((ticket.day_id, ticket.doctor_id), []).append(ticket)

    positions: dict[uuid.UUID, int | None] = {}
    for queue_tickets in by_queue.values():
        waiting = sorted(
            (ticket for ticket in queue_tickets if ticket.status == WAITING_STATUS),
            key=_waiting_order,
        )
        rank_by_id = {ticket.id: index for index, ticket in enumerate(waiting)}
        for ticket in queue_tickets:
            if ticket.status == WAITING_STATUS:
                positions[ticket.id] = rank_by_id[ticket.id]
            elif ticket.status in {CALLED_STATUS, IN_CONSULTATION_STATUS}:
                positions[ticket.id] = 0
            else:
                positions[ticket.id] = None
    return positions
