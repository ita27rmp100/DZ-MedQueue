"""Unit tests for pure cascade queue estimation (no database, no clock)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from app.domain.queue_estimation import (
    EstimatableTicket,
    compute_queue_estimates,
)


def _ticket(
    *,
    ticket_id: uuid.UUID,
    day_id: uuid.UUID,
    doctor_id: uuid.UUID,
    status: str,
    reason_key: str,
    sequence: int,
    created_at: datetime,
    is_emergency: bool = False,
    delay_minutes: int = 0,
    consultation_started_at: datetime | None = None,
    called_at: datetime | None = None,
) -> EstimatableTicket:
    return EstimatableTicket(
        id=ticket_id,
        day_id=day_id,
        doctor_id=doctor_id,
        status=status,
        is_emergency=is_emergency,
        created_at=created_at,
        sequence=sequence,
        reason_key=reason_key,
        delay_minutes=delay_minutes,
        consultation_started_at=consultation_started_at,
        called_at=called_at,
    )


def test_cascade_example_with_absence_delay_and_urgency() -> None:
    """Corrected reference example (also used for docs).

    now = 09:00:00Z. One open day, one doctor.
    - T_cons (EN_CONSULTATION, CONSULTATION 20 + delay 5, started 08:50) remaining 15.
    - T_called (APPELE, CONTROLE 10 + delay 10) starts at 09:15.
    - Waiting (urgence first, then created_at, sequence):
      T_wait_U (URGENCE 10), T_wait_A (CONSULTATION 20 + delay 15),
      T_wait_B (CONTROLE 10), T_wait_C (CONTROLE 10).
    Expected: U 09:35 (35), A 09:45 (45), B 10:20 (80), C 10:30 (90).
    T_done/T_abs are excluded from the cursor.
    """
    day = uuid.uuid4()
    doctor = uuid.uuid4()
    now = datetime(2026, 6, 1, 9, 0, tzinfo=UTC)

    t_done = _ticket(
        ticket_id=uuid.uuid4(),
        day_id=day,
        doctor_id=doctor,
        status="TERMINE",
        reason_key="CONTROLE",
        sequence=0,
        created_at=datetime(2026, 6, 1, 8, 20, tzinfo=UTC),
    )
    t_abs = _ticket(
        ticket_id=uuid.uuid4(),
        day_id=day,
        doctor_id=doctor,
        status="ABSENT",
        reason_key="CONTROLE",
        sequence=1,
        created_at=datetime(2026, 6, 1, 8, 30, tzinfo=UTC),
    )
    t_cons = _ticket(
        ticket_id=uuid.uuid4(),
        day_id=day,
        doctor_id=doctor,
        status="EN_CONSULTATION",
        reason_key="CONSULTATION",
        delay_minutes=5,
        consultation_started_at=datetime(2026, 6, 1, 8, 50, tzinfo=UTC),
        sequence=2,
        created_at=datetime(2026, 6, 1, 8, 35, tzinfo=UTC),
    )
    t_called = _ticket(
        ticket_id=uuid.uuid4(),
        day_id=day,
        doctor_id=doctor,
        status="APPELE",
        reason_key="CONTROLE",
        delay_minutes=10,
        called_at=datetime(2026, 6, 1, 8, 55, tzinfo=UTC),
        sequence=3,
        created_at=datetime(2026, 6, 1, 8, 40, tzinfo=UTC),
    )
    t_wait_a = _ticket(
        ticket_id=uuid.uuid4(),
        day_id=day,
        doctor_id=doctor,
        status="EN_ATTENTE",
        reason_key="CONSULTATION",
        delay_minutes=15,
        sequence=4,
        created_at=datetime(2026, 6, 1, 8, 45, tzinfo=UTC),
    )
    t_wait_b = _ticket(
        ticket_id=uuid.uuid4(),
        day_id=day,
        doctor_id=doctor,
        status="EN_ATTENTE",
        reason_key="CONTROLE",
        delay_minutes=0,
        sequence=5,
        created_at=datetime(2026, 6, 1, 8, 46, tzinfo=UTC),
    )
    t_wait_u = _ticket(
        ticket_id=uuid.uuid4(),
        day_id=day,
        doctor_id=doctor,
        status="EN_ATTENTE",
        reason_key="URGENCE",
        delay_minutes=0,
        sequence=6,
        created_at=datetime(2026, 6, 1, 8, 50, tzinfo=UTC),
        is_emergency=True,
    )
    t_wait_c = _ticket(
        ticket_id=uuid.uuid4(),
        day_id=day,
        doctor_id=doctor,
        status="EN_ATTENTE",
        reason_key="CONTROLE",
        delay_minutes=0,
        sequence=7,
        created_at=datetime(2026, 6, 1, 8, 55, tzinfo=UTC),
    )

    estimates = compute_queue_estimates(
        [t_done, t_abs, t_cons, t_called, t_wait_a, t_wait_b, t_wait_u, t_wait_c],
        now=now,
    )

    assert estimates[t_done.id].estimated_at is None
    assert estimates[t_done.id].estimated_wait_minutes is None
    assert estimates[t_done.id].queue_progress == 100
    assert estimates[t_done.id].estimated_duration_minutes == 10

    assert estimates[t_abs.id].estimated_at is None
    assert estimates[t_abs.id].estimated_wait_minutes is None
    assert estimates[t_abs.id].queue_progress is None

    assert estimates[t_cons.id].estimated_at == datetime(2026, 6, 1, 8, 50, tzinfo=UTC)
    assert estimates[t_cons.id].estimated_wait_minutes == 0
    assert estimates[t_cons.id].queue_progress == 0
    assert estimates[t_cons.id].estimated_duration_minutes == 20

    assert estimates[t_called.id].estimated_at == datetime(
        2026, 6, 1, 9, 15, tzinfo=UTC
    )
    assert estimates[t_called.id].estimated_wait_minutes == 0
    assert estimates[t_called.id].queue_progress == 0

    assert estimates[t_wait_u.id].estimated_at == datetime(
        2026, 6, 1, 9, 35, tzinfo=UTC
    )
    assert estimates[t_wait_u.id].estimated_wait_minutes == 35
    assert estimates[t_wait_u.id].queue_progress is None

    assert estimates[t_wait_a.id].estimated_at == datetime(
        2026, 6, 1, 9, 45, tzinfo=UTC
    )
    assert estimates[t_wait_a.id].estimated_wait_minutes == 45

    assert estimates[t_wait_b.id].estimated_at == datetime(
        2026, 6, 1, 10, 20, tzinfo=UTC
    )
    assert estimates[t_wait_b.id].estimated_wait_minutes == 80

    assert estimates[t_wait_c.id].estimated_at == datetime(
        2026, 6, 1, 10, 30, tzinfo=UTC
    )
    assert estimates[t_wait_c.id].estimated_wait_minutes == 90


def test_cascade_example_when_waiting_a_becomes_absent() -> None:
    """Same situation but A is ABSENT: B 09:45 (45), C 09:55 (55)."""
    day = uuid.uuid4()
    doctor = uuid.uuid4()
    now = datetime(2026, 6, 1, 9, 0, tzinfo=UTC)

    t_done = _ticket(
        ticket_id=uuid.uuid4(),
        day_id=day,
        doctor_id=doctor,
        status="TERMINE",
        reason_key="CONTROLE",
        sequence=0,
        created_at=datetime(2026, 6, 1, 8, 20, tzinfo=UTC),
    )
    t_abs = _ticket(
        ticket_id=uuid.uuid4(),
        day_id=day,
        doctor_id=doctor,
        status="ABSENT",
        reason_key="CONTROLE",
        sequence=1,
        created_at=datetime(2026, 6, 1, 8, 30, tzinfo=UTC),
    )
    t_cons = _ticket(
        ticket_id=uuid.uuid4(),
        day_id=day,
        doctor_id=doctor,
        status="EN_CONSULTATION",
        reason_key="CONSULTATION",
        delay_minutes=5,
        consultation_started_at=datetime(2026, 6, 1, 8, 50, tzinfo=UTC),
        sequence=2,
        created_at=datetime(2026, 6, 1, 8, 35, tzinfo=UTC),
    )
    t_called = _ticket(
        ticket_id=uuid.uuid4(),
        day_id=day,
        doctor_id=doctor,
        status="APPELE",
        reason_key="CONTROLE",
        delay_minutes=10,
        called_at=datetime(2026, 6, 1, 8, 55, tzinfo=UTC),
        sequence=3,
        created_at=datetime(2026, 6, 1, 8, 40, tzinfo=UTC),
    )
    t_wait_a = _ticket(
        ticket_id=uuid.uuid4(),
        day_id=day,
        doctor_id=doctor,
        status="ABSENT",  # became absent
        reason_key="CONSULTATION",
        delay_minutes=15,
        sequence=4,
        created_at=datetime(2026, 6, 1, 8, 45, tzinfo=UTC),
    )
    t_wait_b = _ticket(
        ticket_id=uuid.uuid4(),
        day_id=day,
        doctor_id=doctor,
        status="EN_ATTENTE",
        reason_key="CONTROLE",
        delay_minutes=0,
        sequence=5,
        created_at=datetime(2026, 6, 1, 8, 46, tzinfo=UTC),
    )
    t_wait_u = _ticket(
        ticket_id=uuid.uuid4(),
        day_id=day,
        doctor_id=doctor,
        status="EN_ATTENTE",
        reason_key="URGENCE",
        delay_minutes=0,
        sequence=6,
        created_at=datetime(2026, 6, 1, 8, 50, tzinfo=UTC),
        is_emergency=True,
    )
    t_wait_c = _ticket(
        ticket_id=uuid.uuid4(),
        day_id=day,
        doctor_id=doctor,
        status="EN_ATTENTE",
        reason_key="CONTROLE",
        delay_minutes=0,
        sequence=7,
        created_at=datetime(2026, 6, 1, 8, 55, tzinfo=UTC),
    )

    estimates = compute_queue_estimates(
        [t_done, t_abs, t_cons, t_called, t_wait_a, t_wait_b, t_wait_u, t_wait_c],
        now=now,
    )

    assert estimates[t_wait_u.id].estimated_at == datetime(
        2026, 6, 1, 9, 35, tzinfo=UTC
    )
    assert estimates[t_wait_u.id].estimated_wait_minutes == 35

    assert estimates[t_wait_b.id].estimated_at == datetime(
        2026, 6, 1, 9, 45, tzinfo=UTC
    )
    assert estimates[t_wait_b.id].estimated_wait_minutes == 45

    assert estimates[t_wait_c.id].estimated_at == datetime(
        2026, 6, 1, 9, 55, tzinfo=UTC
    )
    assert estimates[t_wait_c.id].estimated_wait_minutes == 55

    # A is absent: no estimate, excluded from cursor
    assert estimates[t_wait_a.id].estimated_at is None
    assert estimates[t_wait_a.id].estimated_wait_minutes is None
    assert estimates[t_wait_a.id].queue_progress is None


def test_in_consultation_overtime_is_clamped_to_zero_remaining() -> None:
    """A consultation that exceeded its duration leaves 0 remaining (never negative)."""
    day = uuid.uuid4()
    doctor = uuid.uuid4()
    # started 08:00, total 10 min => ended 08:10, but now is 09:00
    now = datetime(2026, 6, 1, 9, 0, tzinfo=UTC)
    in_consult = _ticket(
        ticket_id=uuid.uuid4(),
        day_id=day,
        doctor_id=doctor,
        status="EN_CONSULTATION",
        reason_key="CONTROLE",
        delay_minutes=0,
        consultation_started_at=datetime(2026, 6, 1, 8, 0, tzinfo=UTC),
        sequence=1,
        created_at=datetime(2026, 6, 1, 7, 50, tzinfo=UTC),
    )
    waiting = _ticket(
        ticket_id=uuid.uuid4(),
        day_id=day,
        doctor_id=doctor,
        status="EN_ATTENTE",
        reason_key="CONTROLE",
        delay_minutes=0,
        sequence=2,
        created_at=datetime(2026, 6, 1, 7, 55, tzinfo=UTC),
    )

    estimates = compute_queue_estimates([in_consult, waiting], now=now)

    assert estimates[in_consult.id].estimated_wait_minutes == 0
    # next patient starts now (no negative remaining)
    assert estimates[waiting.id].estimated_at == now
    assert estimates[waiting.id].estimated_wait_minutes == 0


def test_wait_minutes_rounds_up_to_next_minute() -> None:
    """Partial minutes round up (ceil); exact minute stays exact."""
    day = uuid.uuid4()
    doctor = uuid.uuid4()
    now = datetime(2026, 6, 1, 9, 0, 0, tzinfo=UTC)
    # consultation started 08:59:30, total 10 min => ends 09:09:30 => 9min30s remaining
    in_consult = _ticket(
        ticket_id=uuid.uuid4(),
        day_id=day,
        doctor_id=doctor,
        status="EN_CONSULTATION",
        reason_key="CONTROLE",
        delay_minutes=0,
        consultation_started_at=datetime(2026, 6, 1, 8, 59, 30, tzinfo=UTC),
        sequence=1,
        created_at=datetime(2026, 6, 1, 8, 50, tzinfo=UTC),
    )
    waiting = _ticket(
        ticket_id=uuid.uuid4(),
        day_id=day,
        doctor_id=doctor,
        status="EN_ATTENTE",
        reason_key="CONTROLE",
        delay_minutes=0,
        sequence=2,
        created_at=datetime(2026, 6, 1, 8, 51, tzinfo=UTC),
    )

    estimates = compute_queue_estimates([in_consult, waiting], now=now)

    assert estimates[waiting.id].estimated_at == datetime(
        2026, 6, 1, 9, 9, 30, tzinfo=UTC
    )
    # 9 minutes 30 seconds remaining -> rounds up to 10
    assert estimates[waiting.id].estimated_wait_minutes == 10


def test_wait_minutes_exact_minute_is_not_rounded_up() -> None:
    day = uuid.uuid4()
    doctor = uuid.uuid4()
    now = datetime(2026, 6, 1, 9, 0, 0, tzinfo=UTC)
    # started 08:50:00, total 20 min => ends 09:10:00 exactly
    in_consult = _ticket(
        ticket_id=uuid.uuid4(),
        day_id=day,
        doctor_id=doctor,
        status="EN_CONSULTATION",
        reason_key="CONSULTATION",
        delay_minutes=0,
        consultation_started_at=datetime(2026, 6, 1, 8, 50, 0, tzinfo=UTC),
        sequence=1,
        created_at=datetime(2026, 6, 1, 8, 40, tzinfo=UTC),
    )
    waiting = _ticket(
        ticket_id=uuid.uuid4(),
        day_id=day,
        doctor_id=doctor,
        status="EN_ATTENTE",
        reason_key="CONTROLE",
        delay_minutes=0,
        sequence=2,
        created_at=datetime(2026, 6, 1, 8, 41, tzinfo=UTC),
    )

    estimates = compute_queue_estimates([in_consult, waiting], now=now)

    assert estimates[waiting.id].estimated_at == datetime(
        2026, 6, 1, 9, 10, 0, tzinfo=UTC
    )
    assert estimates[waiting.id].estimated_wait_minutes == 10


def test_missing_consultation_started_at_falls_back_to_full_duration() -> None:
    """Defensive: missing start time => conservative remaining = total duration."""
    day = uuid.uuid4()
    doctor = uuid.uuid4()
    now = datetime(2026, 6, 1, 9, 0, tzinfo=UTC)
    in_consult = _ticket(
        ticket_id=uuid.uuid4(),
        day_id=day,
        doctor_id=doctor,
        status="EN_CONSULTATION",
        reason_key="CONSULTATION",  # 20
        delay_minutes=5,  # total 25
        consultation_started_at=None,
        sequence=1,
        created_at=datetime(2026, 6, 1, 8, 50, tzinfo=UTC),
    )
    waiting = _ticket(
        ticket_id=uuid.uuid4(),
        day_id=day,
        doctor_id=doctor,
        status="EN_ATTENTE",
        reason_key="CONTROLE",
        sequence=2,
        created_at=datetime(2026, 6, 1, 8, 55, tzinfo=UTC),
    )

    estimates = compute_queue_estimates([in_consult, waiting], now=now)

    assert estimates[in_consult.id].estimated_wait_minutes == 0
    assert estimates[in_consult.id].estimated_at == now  # fallback anchor
    # conservative: full 25 minutes remaining from now
    assert estimates[waiting.id].estimated_at == datetime(2026, 6, 1, 9, 25, tzinfo=UTC)
    assert estimates[waiting.id].estimated_wait_minutes == 25


def test_estimates_are_grouped_per_day_and_doctor() -> None:
    day_a = uuid.uuid4()
    day_b = uuid.uuid4()
    doctor_a = uuid.uuid4()
    doctor_b = uuid.uuid4()
    now = datetime(2026, 6, 1, 9, 0, tzinfo=UTC)

    # doctor A has a long in-consultation
    in_consult_a = _ticket(
        ticket_id=uuid.uuid4(),
        day_id=day_a,
        doctor_id=doctor_a,
        status="EN_CONSULTATION",
        reason_key="CONSULTATION",
        delay_minutes=0,
        consultation_started_at=datetime(2026, 6, 1, 8, 50, tzinfo=UTC),
        sequence=1,
        created_at=datetime(2026, 6, 1, 8, 40, tzinfo=UTC),
    )
    waiting_a = _ticket(
        ticket_id=uuid.uuid4(),
        day_id=day_a,
        doctor_id=doctor_a,
        status="EN_ATTENTE",
        reason_key="CONTROLE",
        sequence=2,
        created_at=datetime(2026, 6, 1, 8, 41, tzinfo=UTC),
    )
    # doctor B same day, no consultation -> waiting starts now
    waiting_b = _ticket(
        ticket_id=uuid.uuid4(),
        day_id=day_a,
        doctor_id=doctor_b,
        status="EN_ATTENTE",
        reason_key="CONTROLE",
        sequence=3,
        created_at=datetime(2026, 6, 1, 8, 41, tzinfo=UTC),
    )
    # other day, same doctor -> independent
    waiting_other_day = _ticket(
        ticket_id=uuid.uuid4(),
        day_id=day_b,
        doctor_id=doctor_a,
        status="EN_ATTENTE",
        reason_key="CONTROLE",
        sequence=4,
        created_at=datetime(2026, 6, 1, 8, 41, tzinfo=UTC),
    )

    estimates = compute_queue_estimates(
        [in_consult_a, waiting_a, waiting_b, waiting_other_day], now=now
    )

    assert estimates[waiting_a.id].estimated_at == datetime(
        2026, 6, 1, 9, 10, tzinfo=UTC
    )
    assert estimates[waiting_b.id].estimated_at == now
    assert estimates[waiting_b.id].estimated_wait_minutes == 0
    assert estimates[waiting_other_day.id].estimated_at == now
