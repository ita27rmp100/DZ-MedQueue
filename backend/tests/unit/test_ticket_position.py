"""Unit tests for pure patientsAhead computation (no database)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from app.domain.ticket_position import QueueTicket, compute_patients_ahead


def _ticket(
    *,
    day_id: uuid.UUID,
    doctor_id: uuid.UUID,
    status: str,
    sequence: int,
    created_at: datetime,
    is_emergency: bool = False,
    ticket_id: uuid.UUID | None = None,
) -> QueueTicket:
    return QueueTicket(
        id=ticket_id or uuid.uuid4(),
        day_id=day_id,
        doctor_id=doctor_id,
        status=status,
        is_emergency=is_emergency,
        created_at=created_at,
        sequence=sequence,
    )


def test_waiting_rank_is_zero_based_by_emergency_then_created_then_sequence() -> None:
    day = uuid.uuid4()
    doctor = uuid.uuid4()
    t0 = datetime(2026, 1, 1, 8, 0, tzinfo=UTC)
    normal_first = _ticket(
        day_id=day,
        doctor_id=doctor,
        status="EN_ATTENTE",
        sequence=2401,
        created_at=t0,
    )
    normal_second = _ticket(
        day_id=day,
        doctor_id=doctor,
        status="EN_ATTENTE",
        sequence=2402,
        created_at=t0 + timedelta(minutes=5),
    )
    urgent_late = _ticket(
        day_id=day,
        doctor_id=doctor,
        status="EN_ATTENTE",
        sequence=2403,
        created_at=t0 + timedelta(minutes=10),
        is_emergency=True,
    )

    positions = compute_patients_ahead([normal_first, normal_second, urgent_late])

    assert positions[urgent_late.id] == 0
    assert positions[normal_first.id] == 1
    assert positions[normal_second.id] == 2


def test_called_and_in_consultation_are_zero() -> None:
    day = uuid.uuid4()
    doctor = uuid.uuid4()
    t0 = datetime(2026, 1, 1, 8, 0, tzinfo=UTC)
    in_consult = _ticket(
        day_id=day,
        doctor_id=doctor,
        status="EN_CONSULTATION",
        sequence=1,
        created_at=t0,
    )
    called = _ticket(
        day_id=day, doctor_id=doctor, status="APPELE", sequence=2, created_at=t0
    )
    waiting = _ticket(
        day_id=day, doctor_id=doctor, status="EN_ATTENTE", sequence=3, created_at=t0
    )

    positions = compute_patients_ahead([in_consult, called, waiting])

    assert positions[in_consult.id] == 0
    assert positions[called.id] == 0
    assert positions[waiting.id] == 0


def test_terminal_statuses_have_no_position() -> None:
    day = uuid.uuid4()
    doctor = uuid.uuid4()
    t0 = datetime(2026, 1, 1, 8, 0, tzinfo=UTC)
    done = _ticket(
        day_id=day, doctor_id=doctor, status="TERMINE", sequence=1, created_at=t0
    )
    absent = _ticket(
        day_id=day, doctor_id=doctor, status="ABSENT", sequence=2, created_at=t0
    )

    positions = compute_patients_ahead([done, absent])

    assert positions[done.id] is None
    assert positions[absent.id] is None


def test_positions_are_grouped_per_day_and_doctor() -> None:
    day_a = uuid.uuid4()
    day_b = uuid.uuid4()
    doctor_a = uuid.uuid4()
    doctor_b = uuid.uuid4()
    t0 = datetime(2026, 1, 1, 8, 0, tzinfo=UTC)

    a1 = _ticket(
        day_id=day_a, doctor_id=doctor_a, status="EN_ATTENTE", sequence=1, created_at=t0
    )
    a2 = _ticket(
        day_id=day_a,
        doctor_id=doctor_a,
        status="EN_ATTENTE",
        sequence=2,
        created_at=t0 + timedelta(minutes=1),
    )
    b1 = _ticket(
        day_id=day_a, doctor_id=doctor_b, status="EN_ATTENTE", sequence=3, created_at=t0
    )
    other_day = _ticket(
        day_id=day_b, doctor_id=doctor_a, status="EN_ATTENTE", sequence=4, created_at=t0
    )

    positions = compute_patients_ahead([a1, a2, b1, other_day])

    assert positions[a1.id] == 0
    assert positions[a2.id] == 1  # only same doctor/day ahead
    assert positions[b1.id] == 0  # different doctor
    assert positions[other_day.id] == 0  # different day


def test_only_waiting_tickets_count_ahead() -> None:
    day = uuid.uuid4()
    doctor = uuid.uuid4()
    t0 = datetime(2026, 1, 1, 8, 0, tzinfo=UTC)
    done = _ticket(
        day_id=day, doctor_id=doctor, status="TERMINE", sequence=1, created_at=t0
    )
    absent = _ticket(
        day_id=day, doctor_id=doctor, status="ABSENT", sequence=2, created_at=t0
    )
    in_consult = _ticket(
        day_id=day,
        doctor_id=doctor,
        status="EN_CONSULTATION",
        sequence=3,
        created_at=t0,
    )
    waiting = _ticket(
        day_id=day,
        doctor_id=doctor,
        status="EN_ATTENTE",
        sequence=4,
        created_at=t0 + timedelta(minutes=1),
    )

    positions = compute_patients_ahead([done, absent, in_consult, waiting])

    # no waiting ticket ahead of this one
    assert positions[waiting.id] == 0
