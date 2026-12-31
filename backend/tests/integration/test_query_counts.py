"""Query-count regression tests (no N+1) for GET /tickets and GET /bootstrap.

Counts SQL statements via SQLAlchemy before_cursor_execute on the test engine.
The assertion compares a "small" dataset vs a "large" one: the number of
statements must not grow with the amount of data.
"""

from __future__ import annotations

import uuid
from contextlib import contextmanager
from datetime import UTC, date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, func, select, update
from sqlalchemy.orm import Session

from app.models import ConsultationDay, Doctor, Patient, Specialty, Ticket
from app.repositories import user_repository
from scripts import seed

pytestmark = pytest.mark.usefixtures("real_test_database_url", "isolated_days")


@pytest.fixture
def isolated_days(db_session: Session) -> None:
    db_session.execute(
        update(ConsultationDay)
        .where(ConsultationDay.status == "OUVERTE")
        .values(status="FERMEE", closed_at=func.now())
    )
    db_session.flush()


@pytest.fixture
def demo_tokens(client: TestClient, db_session: Session) -> dict[str, dict[str, str]]:
    seed.seed_database(db_session)
    tokens: dict[str, dict[str, str]] = {}
    for account in seed.DEMO_ACCOUNTS:
        response = client.post(
            "/auth/login", json={"email": account.email, "password": account.password}
        )
        assert response.status_code == 200
        tokens[account.role] = {
            "Authorization": f"Bearer {response.json()['access_token']}"
        }
    return tokens


def _free_date(db_session: Session, offset: int = 0) -> date:
    taken = set(db_session.scalars(select(ConsultationDay.date)).all())
    candidate = date(2099, 1, 1) + timedelta(days=offset)
    while candidate in taken:
        candidate += timedelta(days=1)
    return candidate


def _create_day(db_session: Session, *, status: str, day_date: date) -> ConsultationDay:
    day = ConsultationDay(
        date=day_date,
        status=status,
        opened_at=datetime.now(UTC) if status in {"OUVERTE", "FERMEE"} else None,
        closed_at=datetime.now(UTC) if status == "FERMEE" else None,
    )
    db_session.add(day)
    db_session.flush()
    return day


def _get_demo(db_session: Session):
    patient_user = user_repository.get_by_email_lower(db_session, "patient@medqueue.dz")
    doctor = db_session.scalar(
        select(Doctor).where(Doctor.full_name == "Dr. Amine Benali")
    )
    specialty = db_session.scalar(select(Specialty).where(Specialty.code == "MG"))
    assert patient_user is not None and patient_user.patient_id is not None
    assert doctor is not None and specialty is not None
    patient = db_session.get(Patient, patient_user.patient_id)
    assert patient is not None
    return patient_user, doctor, specialty, patient


def _add_ticket(
    db_session: Session,
    *,
    day_id: uuid.UUID,
    sequence: int,
    patient_id: uuid.UUID,
    doctor_id: uuid.UUID,
    specialty_id: uuid.UUID,
    status: str,
    reason_key: str = "CONSULTATION",
    created_at: datetime,
) -> Ticket:
    ticket = Ticket(
        day_id=day_id,
        sequence=sequence,
        patient_id=patient_id,
        doctor_id=doctor_id,
        specialty_id=specialty_id,
        status=status,
        reason_key=reason_key,
        delay_minutes=0,
        created_at=created_at,
    )
    db_session.add(ticket)
    db_session.flush()
    return ticket


def _seed_queue(
    db_session: Session,
    *,
    day: ConsultationDay,
    base_doctor: Doctor,
    specialty: Specialty,
    base_patient: Patient,
    n_extra_doctors: int,
    n_waiting_per_doctor: int,
    sequence_start: int,
    include_base_patient_ticket: bool = True,
) -> int:
    """Add extra doctors and waiting tickets. Returns next sequence."""
    seq = sequence_start
    t0 = datetime(2026, 1, 1, 8, 0, tzinfo=UTC)
    doctors = [base_doctor]
    for i in range(n_extra_doctors):
        doc = Doctor(
            full_name=f"Dr Extra {uuid.uuid4().hex[:8]} {i}",
            specialty_id=specialty.id,
            room=f"Salle {i + 10}",
        )
        db_session.add(doc)
        doctors.append(doc)
    db_session.flush()

    for doc in doctors:
        for _ in range(n_waiting_per_doctor):
            # avoid uq_active_patient_ticket: one active ticket per patient/day.
            unique_patient = Patient(full_name=f"Q {uuid.uuid4().hex[:8]}", phone="")
            db_session.add(unique_patient)
            db_session.flush()
            _add_ticket(
                db_session,
                day_id=day.id,
                sequence=seq,
                patient_id=unique_patient.id,
                doctor_id=doc.id,
                specialty_id=specialty.id,
                status="EN_ATTENTE",
                created_at=t0 + timedelta(minutes=seq - sequence_start),
            )
            seq += 1
    # keep base_patient present with one own ticket too (so patient endpoints return it)
    if include_base_patient_ticket:
        _add_ticket(
            db_session,
            day_id=day.id,
            sequence=seq,
            patient_id=base_patient.id,
            doctor_id=base_doctor.id,
            specialty_id=specialty.id,
            status="EN_ATTENTE",
            created_at=t0 + timedelta(minutes=seq - sequence_start),
        )
        seq += 1
    return seq


@contextmanager
def count_sql(engine):
    counter = {"n": 0}

    def before_cursor_execute(*_args, **_kwargs):  # noqa: ANN002, ANN003
        counter["n"] += 1

    event.listen(engine, "before_cursor_execute", before_cursor_execute)
    try:
        yield counter
    finally:
        event.remove(engine, "before_cursor_execute", before_cursor_execute)


def test_get_tickets_query_count_does_not_grow_with_data(
    client: TestClient,
    db_session: Session,
    engine,
    demo_tokens: dict[str, dict[str, str]],
) -> None:
    _, doctor, specialty, patient = _get_demo(db_session)

    day_small = _create_day(
        db_session, status="OUVERTE", day_date=_free_date(db_session, 0)
    )
    _seed_queue(
        db_session,
        day=day_small,
        base_doctor=doctor,
        specialty=specialty,
        base_patient=patient,
        n_extra_doctors=0,
        n_waiting_per_doctor=1,
        sequence_start=2401,
        include_base_patient_ticket=True,
    )
    with count_sql(engine) as small:
        resp = client.get("/tickets", headers=demo_tokens["SECRETARY"])
    assert resp.status_code == 200
    assert len(resp.json()["tickets"]) >= 2

    # bigger dataset: more doctors and more tickets on the same open day
    _seed_queue(
        db_session,
        day=day_small,
        base_doctor=doctor,
        specialty=specialty,
        base_patient=patient,
        n_extra_doctors=4,
        n_waiting_per_doctor=5,
        sequence_start=5000,
        include_base_patient_ticket=False,  # avoid uq_active_patient_ticket
    )
    with count_sql(engine) as large:
        resp2 = client.get("/tickets", headers=demo_tokens["SECRETARY"])
    assert resp2.status_code == 200
    assert len(resp2.json()["tickets"]) > len(resp.json()["tickets"])

    # no N+1: query count must stay constant (not proportional to rows)
    assert large["n"] == small["n"]


def test_bootstrap_query_count_does_not_grow_for_patient_history(
    client: TestClient,
    db_session: Session,
    engine,
    demo_tokens: dict[str, dict[str, str]],
) -> None:
    _patient_user, doctor, specialty, patient = _get_demo(db_session)

    # small: 1 closed day with 1 ticket for the patient
    day1 = _create_day(db_session, status="FERMEE", day_date=_free_date(db_session, 10))
    _add_ticket(
        db_session,
        day_id=day1.id,
        sequence=2401,
        patient_id=patient.id,
        doctor_id=doctor.id,
        specialty_id=specialty.id,
        status="TERMINE",
        created_at=datetime(2026, 1, 1, 8, 0, tzinfo=UTC),
    )
    # open day (active)
    open_day = _create_day(
        db_session, status="OUVERTE", day_date=_free_date(db_session, 11)
    )
    _add_ticket(
        db_session,
        day_id=open_day.id,
        sequence=2402,
        patient_id=patient.id,
        doctor_id=doctor.id,
        specialty_id=specialty.id,
        status="EN_ATTENTE",
        created_at=datetime(2026, 1, 2, 8, 0, tzinfo=UTC),
    )

    with count_sql(engine) as small:
        resp = client.get("/bootstrap", headers=demo_tokens["PATIENT"])
    assert resp.status_code == 200
    body = resp.json()
    assert body["active_day_id"] == str(open_day.id)
    assert len(body["tickets"]) == 2
    assert all(t["patientId"] == str(patient.id) for t in body["tickets"])

    # large: more closed days with a patient ticket + noise (bigger queues)
    for i in range(6):
        d = _create_day(
            db_session, status="FERMEE", day_date=_free_date(db_session, 20 + i)
        )
        _add_ticket(
            db_session,
            day_id=d.id,
            sequence=3000 + i,
            patient_id=patient.id,
            doctor_id=doctor.id,
            specialty_id=specialty.id,
            status="TERMINE",
            created_at=datetime(2026, 2, 1 + i, 8, 0, tzinfo=UTC),
        )
        # noise: other patients in same day (makes the full queue larger)
        for j in range(3):
            other = Patient(full_name=f"Noise {uuid.uuid4().hex[:8]}", phone="")
            db_session.add(other)
            db_session.flush()
            _add_ticket(
                db_session,
                day_id=d.id,
                sequence=4000 + i * 10 + j,
                patient_id=other.id,
                doctor_id=doctor.id,
                specialty_id=specialty.id,
                status="TERMINE",
                created_at=datetime(2026, 2, 1 + i, 9, j, tzinfo=UTC),
            )

    with count_sql(engine) as large:
        resp2 = client.get("/bootstrap", headers=demo_tokens["PATIENT"])
    assert resp2.status_code == 200
    body2 = resp2.json()
    assert len(body2["tickets"]) > len(body["tickets"])
    # patient still sees only own tickets (history across many days)
    assert all(t["patientId"] == str(patient.id) for t in body2["tickets"])

    # no N+1: constant query count despite more days/tickets/history
    assert large["n"] == small["n"]
