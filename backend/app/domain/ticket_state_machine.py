"""Pure ticket state machine shared by the future ticket service.

No SQLAlchemy session, no ORM mutation, no FastAPI request and no system clock:
the caller injects the UTC ``at`` timestamp and applies the returned
``TransitionPlan`` inside its own transaction.

Two extra guards are *planned* for the service layer (not enforced here, since
this module has no access to the day or to other tickets):
- the consultation day must be ``OUVERTE`` for any transition;
- no other ticket of the same doctor may be ``EN_CONSULTATION`` at start.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal
from uuid import UUID

from app.core.errors import AppError

TICKET_STATUSES: tuple[str, ...] = (
    "EN_ATTENTE",
    "APPELE",
    "EN_CONSULTATION",
    "TERMINE",
    "ABSENT",
)

ACTIVE_STATUSES: frozenset[str] = frozenset({"EN_ATTENTE", "APPELE", "EN_CONSULTATION"})

ALLOWED_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "EN_ATTENTE": ("APPELE", "ABSENT"),
    "APPELE": ("EN_CONSULTATION", "ABSENT"),
    "EN_CONSULTATION": ("TERMINE",),
    "TERMINE": (),
    "ABSENT": (),
}

# Only reachable target statuses have a required role and a timestamp column.
ROLE_FOR_TARGET: dict[str, Literal["SECRETARY", "DOCTOR"]] = {
    "APPELE": "SECRETARY",
    "ABSENT": "SECRETARY",
    "EN_CONSULTATION": "DOCTOR",
    "TERMINE": "DOCTOR",
}

TIMESTAMP_FIELD_FOR_TARGET: dict[str, str] = {
    "APPELE": "called_at",
    "ABSENT": "absence_marked_at",
    "EN_CONSULTATION": "consultation_started_at",
    "TERMINE": "completed_at",
}


@dataclass(frozen=True, slots=True)
class Actor:
    """Authenticated caller, as seen by the pure domain layer."""

    role: str
    doctor_id: UUID | None = None
    user_id: UUID | None = None


@dataclass(frozen=True, slots=True)
class TransitionPlan:
    """Side-effect-free description of an authorized transition."""

    target_status: str
    timestamp_field: str
    timestamp_at: datetime


def allowed_next_states(status: str) -> tuple[str, ...]:
    """Next states from ``status``; unknown statuses allow nothing (fail closed)."""
    return ALLOWED_TRANSITIONS.get(status, ())


def can_transition(current_status: str, target_status: str) -> bool:
    """Whether the pair is in the strict transition graph."""
    return target_status in allowed_next_states(current_status)


def is_terminal_status(status: str) -> bool:
    """Whether no transition can leave ``status`` (unknown statuses included)."""
    return len(allowed_next_states(status)) == 0


def is_active_status(status: str) -> bool:
    """Whether a ticket in ``status`` is still active in the queue."""
    return status in ACTIVE_STATUSES


def invalid_transition_detail(current_status: str, target_status: str) -> str:
    """409 detail with lowercase "transition" for the frontend error normalizer."""
    allowed = allowed_next_states(current_status)
    expected = ", ".join(allowed) if allowed else "aucun"
    return (
        f"transition invalide : {current_status} -> {target_status} "
        f"(attendu : {expected})"
    )


def assert_transition(current_status: str, target_status: str) -> str:
    """Validate the pair or raise ``AppError(409, 'transition invalide : ...')``."""
    if not can_transition(current_status, target_status):
        raise AppError(409, invalid_transition_detail(current_status, target_status))
    return target_status


def plan_transition(
    current_status: str,
    target_status: str,
    actor: Actor,
    *,
    ticket_doctor_id: UUID | None,
    at: datetime,
) -> TransitionPlan:
    """Check the transition (409) then the role and ownership (403).

    Transition errors take precedence over authorization errors, matching
    ``mockBackend.transitionTicket``: every forbidden pair returns 409 whatever
    the caller's role. For doctor actions, "ses patients" means the ticket's
    ``doctor_id`` equals the actor's ``doctor_id``; a missing FK on either side
    fails closed with 403.
    """
    assert_transition(current_status, target_status)

    expected_role = ROLE_FOR_TARGET[target_status]
    if actor.role != expected_role:
        raise AppError(403, "FORBIDDEN")

    if expected_role == "DOCTOR" and (
        actor.doctor_id is None
        or ticket_doctor_id is None
        or actor.doctor_id != ticket_doctor_id
    ):
        raise AppError(403, "FORBIDDEN")

    return TransitionPlan(
        target_status=target_status,
        timestamp_field=TIMESTAMP_FIELD_FOR_TARGET[target_status],
        timestamp_at=at,
    )
