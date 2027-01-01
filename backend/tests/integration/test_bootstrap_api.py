"""Integration tests for /bootstrap on the real test database."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, update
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


def _free_date(db_session: Session):
    from datetime import date

    taken = set(db_session.scalars(select(ConsultationDay.date)).all())
    candidate = date(2099, 1, 1)
    while candidate in taken:
        candidate += timedelta(days=1)
    return candidate


def _create_day(db_session: Session, *, status: str, day_date=None) -> ConsultationDay:
    target = day_date or _free_date(db_session)
    day = ConsultationDay(
        date=target,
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
    day_id,
    sequence,
    patient_id,
    doctor_id,
    specialty_id,
    status,
    reason_key="CONSULTATION",
    created_at=None,
):
    ticket = Ticket(
        day_id=day_id,
        sequence=sequence,
        patient_id=patient_id,
        doctor_id=doctor_id,
        specialty_id=specialty_id,
        status=status,
        reason_key=reason_key,
        delay_minutes=0,
        created_at=created_at or datetime.now(UTC),
    )
    db_session.add(ticket)
    db_session.flush()
    return ticket


def test_bootstrap_requires_auth(client: TestClient) -> None:
    response = client.get("/bootstrap")
    assert response.status_code == 401


def test_bootstrap_shape_and_snake_case_keys(
    client: TestClient, db_session: Session, demo_tokens: dict[str, dict[str, str]]
) -> None:
    day = _create_day(db_session, status="OUVERTE")
    _, doctor, specialty, patient = _get_demo(db_session)
    _add_ticket(
        db_session,
        day_id=day.id,
        sequence=2401,
        patient_id=patient.id,
        doctor_id=doctor.id,
        specialty_id=specialty.id,
        status="EN_ATTENTE",
    )

    response = client.get("/bootstrap", headers=demo_tokens["SECRETARY"])

    assert response.status_code == 200
    body = response.json()
    assert set(body.keys()) == {
        "clinic",
        "specialties",
        "doctors",
        "patients",
        "days",
        "active_day_id",
        "tickets",
        "server_time",
    }
    assert body["active_day_id"] == str(day.id)
    assert isinstance(body["server_time"], str)
    assert body["clinic"]["name"] == "Cabinet Médical El Djazair"
    assert body["patients"]  # secretary sees patients
    ticket = body["tickets"][0]
    assert ticket["patientsAhead"] == 0
    # 24.2: open day, first waiting ticket (no one ahead) starts at server_time.
    assert ticket["estimatedAt"] == body["server_time"]
    assert ticket["estimatedWaitMinutes"] == 0
    assert ticket["queueProgress"] is None


def test_bootstrap_patients_empty_for_non_secretary(
    client: TestClient, db_session: Session, demo_tokens: dict[str, dict[str, str]]
) -> None:
    _create_day(db_session, status="OUVERTE")

    patient_resp = client.get("/bootstrap", headers=demo_tokens["PATIENT"])
    doctor_resp = client.get("/bootstrap", headers=demo_tokens["DOCTOR"])

    assert patient_resp.status_code == 200
    assert doctor_resp.status_code == 200
    assert patient_resp.json()["patients"] == []
    assert doctor_resp.json()["patients"] == []
    # secretary still sees them
    sec = client.get("/bootstrap", headers=demo_tokens["SECRETARY"])
    assert len(sec.json()["patients"]) >= 1


def test_bootstrap_active_day_id_null_when_no_open_day(
    client: TestClient, db_session: Session, demo_tokens: dict[str, dict[str, str]]
) -> None:
    _create_day(db_session, status="PLANIFIEE")

    response = client.get("/bootstrap", headers=demo_tokens["SECRETARY"])

    assert response.status_code == 200
    body = response.json()
    assert body["active_day_id"] is None
    assert body["tickets"] == []


def test_bootstrap_patient_sees_all_own_tickets_across_days_including_closed(
    client: TestClient, db_session: Session, demo_tokens: dict[str, dict[str, str]]
) -> None:
    # closed day (yesterday) with patient's ticket -> must still appear (history)
    closed_day = _create_day(
        db_session, status="FERMEE", day_date=_free_date(db_session)
    )
    open_day = _create_day(
        db_session, status="OUVERTE", day_date=_free_date(db_session)
    )
    _, doctor, specialty, patient = _get_demo(db_session)
    other = Patient(full_name=f"Autre {uuid.uuid4().hex[:6]}", phone="")
    db_session.add(other)
    db_session.flush()

    _add_ticket(
        db_session,
        day_id=closed_day.id,
        sequence=2401,
        patient_id=patient.id,
        doctor_id=doctor.id,
        specialty_id=specialty.id,
        status="TERMINE",
        created_at=datetime(2026, 1, 1, 8, 0, tzinfo=UTC),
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
    # other patient's ticket should not leak
    _add_ticket(
        db_session,
        day_id=open_day.id,
        sequence=2403,
        patient_id=other.id,
        doctor_id=doctor.id,
        specialty_id=specialty.id,
        status="EN_ATTENTE",
        created_at=datetime(2026, 1, 2, 8, 5, tzinfo=UTC),
    )

    response = client.get("/bootstrap", headers=demo_tokens["PATIENT"])

    assert response.status_code == 200
    body = response.json()
    ids_days = {(t["dayId"], t["status"]) for t in body["tickets"]}
    # patient's closed-day ticket is present
    assert (str(closed_day.id), "TERMINE") in ids_days
    assert (str(open_day.id), "EN_ATTENTE") in ids_days
    # no other patient's ticket
    assert all(t["patientId"] == str(patient.id) for t in body["tickets"])
    # active day is the open one
    assert body["active_day_id"] == str(open_day.id)


def test_bootstrap_secretary_and_doctor_get_open_day_tickets_only(
    client: TestClient, db_session: Session, demo_tokens: dict[str, dict[str, str]]
) -> None:
    closed_day = _create_day(
        db_session, status="FERMEE", day_date=_free_date(db_session)
    )
    open_day = _create_day(
        db_session, status="OUVERTE", day_date=_free_date(db_session)
    )
    _, doctor, specialty, patient = _get_demo(db_session)
    _add_ticket(
        db_session,
        day_id=closed_day.id,
        sequence=2401,
        patient_id=patient.id,
        doctor_id=doctor.id,
        specialty_id=specialty.id,
        status="TERMINE",
    )
    _add_ticket(
        db_session,
        day_id=open_day.id,
        sequence=2402,
        patient_id=patient.id,
        doctor_id=doctor.id,
        specialty_id=specialty.id,
        status="EN_ATTENTE",
    )

    sec = client.get("/bootstrap", headers=demo_tokens["SECRETARY"]).json()
    doc = client.get("/bootstrap", headers=demo_tokens["DOCTOR"]).json()

    assert {t["dayId"] for t in sec["tickets"]} == {str(open_day.id)}
    assert {t["dayId"] for t in doc["tickets"]} == {str(open_day.id)}
