"""Integration tests for PostgreSQL constraints on the real test database.

Each test runs inside a transaction rolled back by the db_session fixture.
No test commits data and no URL is ever displayed.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import ConsultationDay, Doctor, Patient, Specialty, Ticket, User

pytestmark = pytest.mark.usefixtures("real_test_database_url")


def _uid() -> str:
    return uuid4().hex[:10]


def _day_date(offset: int) -> date:
    # Far future range to avoid collisions with existing committed rows.
    return date(2099, 1, 1) + timedelta(days=offset)


def _make_specialty(*, code: str | None = None) -> Specialty:
    token = _uid()
    return Specialty(
        code=(code or f"S{token[:6].upper()}"),
        name_fr=f"Specialite {token}",
        name_ar=f"اختصاص {token}",
        default_reason="CONSULTATION",
        default_duration_minutes=15,
    )


def _make_doctor(specialty: Specialty) -> Doctor:
    token = _uid()
    return Doctor(full_name=f"Dr Test {token}", specialty=specialty, room="A1")


def _make_patient() -> Patient:
    token = _uid()
    return Patient(full_name=f"Patient {token}", phone=f"+2135{token}")


def _make_user(
    *,
    role: str,
    patient: Patient | None = None,
    doctor: Doctor | None = None,
) -> User:
    token = _uid()
    return User(
        full_name=f"User {token}",
        email=f"user.{token}@example.test",
        password_hash="not-a-real-hash",
        role=role,
        patient=patient,
        doctor=doctor,
    )


def _make_open_day(*, day_date: date, opened_by: User | None = None) -> ConsultationDay:
    return ConsultationDay(
        date=day_date,
        status="OUVERTE",
        opened_at=datetime.now(UTC),
        closed_at=None,
        opened_by_user=opened_by,
    )


def _make_ticket(
    *,
    day: ConsultationDay,
    patient: Patient,
    doctor: Doctor,
    sequence: int,
    reason_key: str = "CONSULTATION",
    status: str = "EN_ATTENTE",
) -> Ticket:
    return Ticket(
        sequence=sequence,
        day=day,
        patient=patient,
        doctor=doctor,
        specialty_id=doctor.specialty_id,
        reason_key=reason_key,
        status=status,
        delay_minutes=0,
    )


def _persist_graph(
    db_session: Session, *, day_status: str = "OUVERTE", day_offset: int = 0
) -> dict[str, object]:
    specialty = _make_specialty()
    doctor = _make_doctor(specialty)
    patient = _make_patient()
    secretary = _make_user(role="SECRETARY")
    day = ConsultationDay(
        date=_day_date(day_offset),
        status=day_status,
        opened_at=(datetime.now(UTC) if day_status != "PLANIFIEE" else None),
        closed_at=(datetime.now(UTC) if day_status == "FERMEE" else None),
        opened_by_user=secretary,
    )
    db_session.add_all([specialty, doctor, patient, secretary, day])
    db_session.flush()
    return {
        "specialty": specialty,
        "doctor": doctor,
        "patient": patient,
        "secretary": secretary,
        "day": day,
    }


def test_email_unique_case_insensitive(db_session: Session) -> None:
    token = _uid()
    first = User(
        full_name="First Secretary",
        email=f"Test.{token}@Example.TEST",
        password_hash="not-a-real-hash",
        role="SECRETARY",
    )
    second = User(
        full_name="Second Secretary",
        email=f"test.{token}@example.test",
        password_hash="not-a-real-hash",
        role="SECRETARY",
    )
    db_session.add(first)
    db_session.flush()

    db_session.add(second)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_only_one_open_day(db_session: Session) -> None:
    existing_open = db_session.scalar(
        select(ConsultationDay).where(ConsultationDay.status == "OUVERTE")
    )
    if existing_open is None:
        secretary = _make_user(role="SECRETARY")
        db_session.add(secretary)
        db_session.add(_make_open_day(day_date=_day_date(100), opened_by=secretary))
        db_session.flush()

    conflicting = _make_open_day(day_date=_day_date(101))
    db_session.add(conflicting)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_one_consultation_per_doctor_per_day(db_session: Session) -> None:
    graph = _persist_graph(db_session, day_offset=10)
    day = graph["day"]
    doctor = graph["doctor"]
    first_patient = graph["patient"]
    second_patient = _make_patient()
    assert isinstance(day, ConsultationDay)
    assert isinstance(doctor, Doctor)
    assert isinstance(first_patient, Patient)

    db_session.add(second_patient)
    db_session.add(
        _make_ticket(
            day=day,
            patient=first_patient,
            doctor=doctor,
            sequence=2401,
            status="EN_CONSULTATION",
        )
    )
    db_session.flush()

    db_session.add(
        _make_ticket(
            day=day,
            patient=second_patient,
            doctor=doctor,
            sequence=2402,
            status="EN_CONSULTATION",
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_one_active_ticket_per_patient_per_day(db_session: Session) -> None:
    graph = _persist_graph(db_session, day_offset=20)
    day = graph["day"]
    doctor = graph["doctor"]
    patient = graph["patient"]
    other_doctor = _make_doctor(graph["specialty"])  # type: ignore[arg-type]
    assert isinstance(day, ConsultationDay)
    assert isinstance(doctor, Doctor)
    assert isinstance(patient, Patient)

    db_session.add(other_doctor)
    db_session.add(
        _make_ticket(
            day=day,
            patient=patient,
            doctor=doctor,
            sequence=2401,
            status="EN_ATTENTE",
        )
    )
    db_session.flush()

    db_session.add(
        _make_ticket(
            day=day,
            patient=patient,
            doctor=other_doctor,
            sequence=2402,
            status="EN_ATTENTE",
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_finished_ticket_does_not_block_new_active_ticket(
    db_session: Session,
) -> None:
    graph = _persist_graph(db_session, day_offset=30)
    day = graph["day"]
    doctor = graph["doctor"]
    patient = graph["patient"]
    assert isinstance(day, ConsultationDay)
    assert isinstance(doctor, Doctor)
    assert isinstance(patient, Patient)

    finished = _make_ticket(
        day=day,
        patient=patient,
        doctor=doctor,
        sequence=2401,
        status="TERMINE",
    )
    db_session.add(finished)
    db_session.flush()

    active = _make_ticket(
        day=day,
        patient=patient,
        doctor=doctor,
        sequence=2402,
        status="EN_ATTENTE",
    )
    db_session.add(active)
    db_session.flush()  # must NOT raise

    assert active.id is not None


def test_generated_columns_are_computed_by_postgresql(db_session: Session) -> None:
    graph = _persist_graph(db_session, day_offset=40)
    day = graph["day"]
    doctor = graph["doctor"]
    patient = graph["patient"]
    other_patient = _make_patient()
    assert isinstance(day, ConsultationDay)
    assert isinstance(doctor, Doctor)
    assert isinstance(patient, Patient)

    db_session.add(other_patient)
    urgent = _make_ticket(
        day=day,
        patient=patient,
        doctor=doctor,
        sequence=2401,
        reason_key="URGENCE",
        status="EN_ATTENTE",
    )
    non_urgent = _make_ticket(
        day=day,
        patient=other_patient,
        doctor=doctor,
        sequence=2402,
        reason_key="CONSULTATION",
        status="EN_ATTENTE",
    )
    db_session.add_all([urgent, non_urgent])
    db_session.flush()
    db_session.refresh(urgent)
    db_session.refresh(non_urgent)

    assert urgent.number == "MQ-2401"
    assert urgent.is_emergency is True
    assert non_urgent.number == "MQ-2402"
    assert non_urgent.is_emergency is False


def test_on_delete_restrict_blocks_referenced_parent(db_session: Session) -> None:
    graph = _persist_graph(db_session, day_offset=50)
    specialty = graph["specialty"]
    assert isinstance(specialty, Specialty)

    db_session.delete(specialty)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    # A referenced patient must also be protected.
    graph2 = _persist_graph(db_session, day_offset=51)
    day = graph2["day"]
    doctor = graph2["doctor"]
    patient = graph2["patient"]
    assert isinstance(day, ConsultationDay)
    assert isinstance(doctor, Doctor)
    assert isinstance(patient, Patient)

    ticket = _make_ticket(
        day=day, patient=patient, doctor=doctor, sequence=2401, status="TERMINE"
    )
    db_session.add(ticket)
    db_session.flush()

    db_session.delete(patient)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_on_delete_set_null_detaches_opened_by_user(db_session: Session) -> None:
    graph = _persist_graph(db_session, day_offset=60)
    secretary = graph["secretary"]
    day = graph["day"]
    assert isinstance(secretary, User)
    assert isinstance(day, ConsultationDay)
    assert day.opened_by == secretary.id

    db_session.delete(secretary)
    db_session.flush()
    db_session.refresh(day)

    assert day.opened_by is None
    assert day.opened_by_user is None
