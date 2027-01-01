"""Integration tests for /tickets on the real test database.

All data is created inside db_session's rollback-only transaction.
"""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.models import ConsultationDay, Doctor, Patient, Specialty, Ticket, User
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


def _free_date(db_session: Session) -> date:
    taken = set(db_session.scalars(select(ConsultationDay.date)).all())
    candidate = date(2099, 1, 1)
    while candidate in taken:
        candidate += timedelta(days=1)
    return candidate


def _create_day(
    db_session: Session, *, status: str, day_date: date | None = None
) -> ConsultationDay:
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


def _get_demo(db_session: Session) -> tuple[User, Doctor, Specialty, Patient]:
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
    is_emergency: bool | None = None,
    created_at: datetime | None = None,
) -> Ticket:
    # is_emergency is generated from reason_key in DB; reason_key drives it.
    if is_emergency and reason_key != "URGENCE":
        reason_key = "URGENCE"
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


def test_get_tickets_requires_auth(client: TestClient) -> None:
    response = client.get("/tickets")
    assert response.status_code == 401
    assert response.json() == {"detail": "UNAUTHORIZED"}


def test_get_tickets_returns_open_day_by_default_and_snake_case_keys(
    client: TestClient, db_session: Session, demo_tokens: dict[str, dict[str, str]]
) -> None:
    day = _create_day(db_session, status="OUVERTE")
    patient_user, doctor, specialty, patient = _get_demo(db_session)
    _add_ticket(
        db_session,
        day_id=day.id,
        sequence=2401,
        patient_id=patient.id,
        doctor_id=doctor.id,
        specialty_id=specialty.id,
        status="EN_ATTENTE",
    )

    response = client.get("/tickets", headers=demo_tokens["SECRETARY"])

    assert response.status_code == 200
    body = response.json()
    assert set(body.keys()) == {"tickets", "stats", "server_time"}
    assert body["stats"]["total"] == 1
    assert body["stats"]["waiting"] == 1
    assert len(body["tickets"]) == 1
    ticket = body["tickets"][0]
    assert ticket["number"] == "MQ-2401"
    assert ticket["patientName"] == patient.full_name
    assert ticket["doctorName"] == doctor.full_name
    # 24.2: open day, first waiting ticket (no one ahead) starts at server_time.
    assert ticket["estimatedAt"] == body["server_time"]
    assert ticket["estimatedWaitMinutes"] == 0
    assert ticket["queueProgress"] is None
    assert ticket["patientsAhead"] == 0
    assert ticket["estimatedDurationMinutes"] == 20


def test_visibility_patient_sees_only_own_tickets(
    client: TestClient, db_session: Session, demo_tokens: dict[str, dict[str, str]]
) -> None:
    day = _create_day(db_session, status="OUVERTE")
    patient_user, doctor, specialty, patient = _get_demo(db_session)
    other = Patient(full_name=f"Autre {uuid.uuid4().hex[:6]}", phone="")
    db_session.add(other)
    db_session.flush()
    _add_ticket(
        db_session,
        day_id=day.id,
        sequence=2401,
        patient_id=patient.id,
        doctor_id=doctor.id,
        specialty_id=specialty.id,
        status="EN_ATTENTE",
    )
    _add_ticket(
        db_session,
        day_id=day.id,
        sequence=2402,
        patient_id=other.id,
        doctor_id=doctor.id,
        specialty_id=specialty.id,
        status="EN_ATTENTE",
    )

    response = client.get("/tickets", headers=demo_tokens["PATIENT"])

    assert response.status_code == 200
    body = response.json()
    assert [t["patientId"] for t in body["tickets"]] == [str(patient.id)]
    # stats scoped to visible tickets (patient sees only own)
    assert body["stats"]["total"] == 1
    assert body["stats"]["waiting"] == 1


def test_visibility_doctor_sees_only_his_doctor_tickets(
    client: TestClient, db_session: Session, demo_tokens: dict[str, dict[str, str]]
) -> None:
    day = _create_day(db_session, status="OUVERTE")
    _, doctor_a, specialty, patient = _get_demo(db_session)
    doctor_b = Doctor(
        full_name=f"Dr Other {uuid.uuid4().hex[:6]}",
        specialty_id=specialty.id,
        room="Salle 9",
    )
    other_patient = Patient(full_name=f"Autre {uuid.uuid4().hex[:6]}", phone="")
    db_session.add(doctor_b)
    db_session.add(other_patient)
    db_session.flush()
    _add_ticket(
        db_session,
        day_id=day.id,
        sequence=2401,
        patient_id=patient.id,
        doctor_id=doctor_a.id,
        specialty_id=specialty.id,
        status="EN_ATTENTE",
    )
    _add_ticket(
        db_session,
        day_id=day.id,
        sequence=2402,
        patient_id=other_patient.id,
        doctor_id=doctor_b.id,
        specialty_id=specialty.id,
        status="EN_ATTENTE",
    )

    response = client.get("/tickets", headers=demo_tokens["DOCTOR"])

    assert response.status_code == 200
    body = response.json()
    assert len(body["tickets"]) == 1
    assert body["tickets"][0]["doctorId"] == str(doctor_a.id)
    assert body["stats"]["total"] == 1


def test_secretary_sees_all_and_stats_before_filters(
    client: TestClient, db_session: Session, demo_tokens: dict[str, dict[str, str]]
) -> None:
    day = _create_day(db_session, status="OUVERTE")
    _, doctor, specialty, patient = _get_demo(db_session)
    other = Patient(full_name="Autre Patient", phone="")
    db_session.add(other)
    db_session.flush()
    _add_ticket(
        db_session,
        day_id=day.id,
        sequence=2401,
        patient_id=patient.id,
        doctor_id=doctor.id,
        specialty_id=specialty.id,
        status="EN_ATTENTE",
    )
    _add_ticket(
        db_session,
        day_id=day.id,
        sequence=2402,
        patient_id=other.id,
        doctor_id=doctor.id,
        specialty_id=specialty.id,
        status="TERMINE",
    )

    response = client.get(
        "/tickets", params={"status": "EN_ATTENTE"}, headers=demo_tokens["SECRETARY"]
    )

    assert response.status_code == 200
    body = response.json()
    assert len(body["tickets"]) == 1
    assert body["tickets"][0]["status"] == "EN_ATTENTE"
    # stats computed before status/search filters
    assert body["stats"]["total"] == 2
    assert body["stats"]["waiting"] == 1
    assert body["stats"]["completed"] == 1


def test_patients_ahead_computed_on_full_queue_even_when_filtered(
    client: TestClient, db_session: Session, demo_tokens: dict[str, dict[str, str]]
) -> None:
    day = _create_day(db_session, status="OUVERTE")
    _, doctor, specialty, patient = _get_demo(db_session)
    other = Patient(full_name="Autre Visible", phone="")
    db_session.add(other)
    db_session.flush()
    t0 = datetime(2026, 1, 1, 8, 0, tzinfo=UTC)
    # other patient is ahead in queue
    _add_ticket(
        db_session,
        day_id=day.id,
        sequence=2401,
        patient_id=other.id,
        doctor_id=doctor.id,
        specialty_id=specialty.id,
        status="EN_ATTENTE",
        created_at=t0,
    )
    mine = _add_ticket(
        db_session,
        day_id=day.id,
        sequence=2402,
        patient_id=patient.id,
        doctor_id=doctor.id,
        specialty_id=specialty.id,
        status="EN_ATTENTE",
        created_at=t0 + timedelta(minutes=1),
    )

    response = client.get("/tickets", headers=demo_tokens["PATIENT"])

    assert response.status_code == 200
    body = response.json()
    assert len(body["tickets"]) == 1
    # patient sees only own ticket but patientsAhead reflects full queue
    assert body["tickets"][0]["id"] == str(mine.id)
    assert body["tickets"][0]["patientsAhead"] == 1


def test_post_ticket_requires_auth(client: TestClient) -> None:
    response = client.post("/tickets", json={})
    assert response.status_code == 401


def test_patient_can_create_ticket_for_self_sequence_global_and_specialty_from_doctor(
    client: TestClient, db_session: Session, demo_tokens: dict[str, dict[str, str]]
) -> None:
    # previous day has a ticket with a high global sequence
    prev_day = _create_day(db_session, status="FERMEE", day_date=_free_date(db_session))
    patient_user, doctor, specialty, patient = _get_demo(db_session)
    _add_ticket(
        db_session,
        day_id=prev_day.id,
        sequence=2450,
        patient_id=patient.id,
        doctor_id=doctor.id,
        specialty_id=specialty.id,
        status="TERMINE",
    )
    open_day = _create_day(
        db_session, status="OUVERTE", day_date=_free_date(db_session)
    )

    other_specialty = Specialty(
        code=f"XX{uuid.uuid4().hex[:4]}",
        name_fr="Autre",
        name_ar="اخرى",
        default_reason="CONSULTATION",
        default_duration_minutes=30,
    )
    db_session.add(other_specialty)
    db_session.flush()

    response = client.post(
        "/tickets",
        headers=demo_tokens["PATIENT"],
        json={
            "doctorId": str(doctor.id),
            "reasonKey": "CONTROLE",
            # wrong specialtyId sent by frontend: must be accepted and ignored
            "specialtyId": str(other_specialty.id),
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert set(body.keys()) == {"ticket", "tickets"}
    ticket = body["ticket"]
    # global sequence continues after previous day's last number
    assert ticket["sequence"] == 2451
    assert ticket["number"] == "MQ-2451"
    # specialty derived from doctor, not from payload
    assert ticket["specialtyId"] == str(doctor.specialty_id)
    assert ticket["specialtyId"] == str(specialty.id)
    assert ticket["specialtyId"] != str(other_specialty.id)
    assert ticket["patientId"] == str(patient.id)
    assert ticket["reasonKey"] == "CONTROLE"
    assert ticket["isEmergency"] is False
    assert ticket["status"] == "EN_ATTENTE"
    # response tickets follow bootstrap visibility (patient sees own history)
    day_ids = {t["dayId"] for t in body["tickets"]}
    assert str(prev_day.id) in day_ids
    assert str(open_day.id) in day_ids
    assert all(t["patientId"] == str(patient.id) for t in body["tickets"])


def test_secretary_can_create_urgence_for_existing_patient(
    client: TestClient, db_session: Session, demo_tokens: dict[str, dict[str, str]]
) -> None:
    open_day = _create_day(
        db_session, status="OUVERTE", day_date=_free_date(db_session)
    )
    _, doctor, specialty, patient = _get_demo(db_session)

    response = client.post(
        "/tickets",
        headers=demo_tokens["SECRETARY"],
        json={
            "doctorId": str(doctor.id),
            "patientId": str(patient.id),
            "reasonKey": "URGENCE",
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert body["ticket"]["isEmergency"] is True
    assert body["ticket"]["reasonKey"] == "URGENCE"
    assert body["ticket"]["specialtyId"] == str(doctor.specialty_id)
    # secretary gets open-day queue visibility
    assert any(t["id"] == body["ticket"]["id"] for t in body["tickets"])
    assert str(open_day.id) == body["ticket"]["dayId"]


def test_post_ticket_rejects_doctor_role(
    client: TestClient, db_session: Session, demo_tokens: dict[str, dict[str, str]]
) -> None:
    _create_day(db_session, status="OUVERTE", day_date=_free_date(db_session))
    _, doctor, _, patient = _get_demo(db_session)
    response = client.post(
        "/tickets",
        headers=demo_tokens["DOCTOR"],
        json={
            "doctorId": str(doctor.id),
            "patientId": str(patient.id),
            "reasonKey": "CONSULTATION",
        },
    )
    assert response.status_code == 403
    assert response.json() == {"detail": "FORBIDDEN"}


def test_post_ticket_rejects_patient_urgence(
    client: TestClient, db_session: Session, demo_tokens: dict[str, dict[str, str]]
) -> None:
    _create_day(db_session, status="OUVERTE", day_date=_free_date(db_session))
    _, doctor, _, _ = _get_demo(db_session)
    response = client.post(
        "/tickets",
        headers=demo_tokens["PATIENT"],
        json={"doctorId": str(doctor.id), "reasonKey": "URGENCE"},
    )
    assert response.status_code == 403
    assert response.json() == {"detail": "FORBIDDEN"}


def test_post_ticket_rejects_patient_creating_for_other_patient(
    client: TestClient, db_session: Session, demo_tokens: dict[str, dict[str, str]]
) -> None:
    _create_day(db_session, status="OUVERTE", day_date=_free_date(db_session))
    _, doctor, _, _ = _get_demo(db_session)
    other = Patient(full_name=f"Autre {uuid.uuid4().hex[:6]}", phone="")
    db_session.add(other)
    db_session.flush()
    response = client.post(
        "/tickets",
        headers=demo_tokens["PATIENT"],
        json={
            "doctorId": str(doctor.id),
            "patientId": str(other.id),
            "reasonKey": "CONSULTATION",
        },
    )
    assert response.status_code == 403
    assert response.json() == {"detail": "FORBIDDEN"}


def test_post_ticket_secretary_missing_or_unknown_patient(
    client: TestClient, db_session: Session, demo_tokens: dict[str, dict[str, str]]
) -> None:
    _create_day(db_session, status="OUVERTE", day_date=_free_date(db_session))
    _, doctor, _, _ = _get_demo(db_session)

    missing = client.post(
        "/tickets",
        headers=demo_tokens["SECRETARY"],
        json={"doctorId": str(doctor.id), "reasonKey": "CONSULTATION"},
    )
    assert missing.status_code == 404
    assert missing.json() == {"detail": "NOT_FOUND"}

    unknown = client.post(
        "/tickets",
        headers=demo_tokens["SECRETARY"],
        json={
            "doctorId": str(doctor.id),
            "patientId": str(uuid.uuid4()),
            "reasonKey": "CONSULTATION",
        },
    )
    assert unknown.status_code == 404
    assert unknown.json() == {"detail": "NOT_FOUND"}


def test_post_ticket_rejects_unknown_doctor(
    client: TestClient, db_session: Session, demo_tokens: dict[str, dict[str, str]]
) -> None:
    _create_day(db_session, status="OUVERTE", day_date=_free_date(db_session))
    _, doctor_demo, _, patient = _get_demo(db_session)
    response = client.post(
        "/tickets",
        headers=demo_tokens["SECRETARY"],
        json={
            "doctorId": str(uuid.uuid4()),
            "patientId": str(patient.id),
            "reasonKey": "CONSULTATION",
        },
    )
    assert response.status_code == 404
    assert response.json() == {"detail": "NOT_FOUND"}


def test_post_ticket_rejects_when_no_open_day(
    client: TestClient, db_session: Session, demo_tokens: dict[str, dict[str, str]]
) -> None:
    _create_day(db_session, status="FERMEE", day_date=_free_date(db_session))
    _, doctor, _, patient = _get_demo(db_session)
    response = client.post(
        "/tickets",
        headers=demo_tokens["SECRETARY"],
        json={
            "doctorId": str(doctor.id),
            "patientId": str(patient.id),
            "reasonKey": "CONSULTATION",
        },
    )
    assert response.status_code == 409
    assert response.json() == {"detail": "DAY_NOT_OPEN"}


def test_post_ticket_rejects_when_patient_already_has_active_ticket(
    client: TestClient, db_session: Session, demo_tokens: dict[str, dict[str, str]]
) -> None:
    day = _create_day(db_session, status="OUVERTE", day_date=_free_date(db_session))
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

    response = client.post(
        "/tickets",
        headers=demo_tokens["PATIENT"],
        json={"doctorId": str(doctor.id), "reasonKey": "CONSULTATION"},
    )

    assert response.status_code == 409
    assert response.json() == {"detail": "TICKET_ALREADY_ACTIVE"}


def test_patch_ticket_status_requires_auth(client: TestClient) -> None:
    response = client.patch(
        f"/tickets/{uuid.uuid4()}/status", json={"status": "APPELE"}
    )
    assert response.status_code == 401


def test_patch_ticket_status_rejects_patient_before_ticket_read(
    client: TestClient, db_session: Session, demo_tokens: dict[str, dict[str, str]]
) -> None:
    # random id: route must reject by role before loading ticket (no 404 leak)
    response = client.patch(
        f"/tickets/{uuid.uuid4()}/status",
        headers=demo_tokens["PATIENT"],
        json={"status": "APPELE"},
    )
    assert response.status_code == 403
    assert response.json() == {"detail": "FORBIDDEN"}


def test_patch_ticket_status_unknown_ticket_404(
    client: TestClient, db_session: Session, demo_tokens: dict[str, dict[str, str]]
) -> None:
    _create_day(db_session, status="OUVERTE", day_date=_free_date(db_session))
    response = client.patch(
        f"/tickets/{uuid.uuid4()}/status",
        headers=demo_tokens["SECRETARY"],
        json={"status": "APPELE"},
    )
    assert response.status_code == 404
    assert response.json() == {"detail": "NOT_FOUND"}


def test_patch_ticket_status_day_not_open_409(
    client: TestClient, db_session: Session, demo_tokens: dict[str, dict[str, str]]
) -> None:
    day = _create_day(db_session, status="FERMEE", day_date=_free_date(db_session))
    _, doctor, specialty, patient = _get_demo(db_session)
    ticket = _add_ticket(
        db_session,
        day_id=day.id,
        sequence=2401,
        patient_id=patient.id,
        doctor_id=doctor.id,
        specialty_id=specialty.id,
        status="EN_ATTENTE",
    )

    response = client.patch(
        f"/tickets/{ticket.id}/status",
        headers=demo_tokens["SECRETARY"],
        json={"status": "APPELE"},
    )

    assert response.status_code == 409
    assert response.json() == {"detail": "DAY_NOT_OPEN"}


def test_patch_ticket_status_invalid_transition_409_contains_transition(
    client: TestClient, db_session: Session, demo_tokens: dict[str, dict[str, str]]
) -> None:
    day = _create_day(db_session, status="OUVERTE", day_date=_free_date(db_session))
    _, doctor, specialty, patient = _get_demo(db_session)
    ticket = _add_ticket(
        db_session,
        day_id=day.id,
        sequence=2401,
        patient_id=patient.id,
        doctor_id=doctor.id,
        specialty_id=specialty.id,
        status="EN_ATTENTE",
    )

    response = client.patch(
        f"/tickets/{ticket.id}/status",
        headers=demo_tokens["DOCTOR"],
        json={"status": "TERMINE"},
    )

    assert response.status_code == 409
    detail = response.json()["detail"]
    assert "transition" in detail
    assert "EN_ATTENTE" in detail
    assert "TERMINE" in detail


def test_patch_ticket_status_forbidden_when_doctor_not_owner(
    client: TestClient, db_session: Session, demo_tokens: dict[str, dict[str, str]]
) -> None:
    day = _create_day(db_session, status="OUVERTE", day_date=_free_date(db_session))
    _, doctor_a, specialty, patient = _get_demo(db_session)
    other_doctor = Doctor(
        full_name=f"Dr Other {uuid.uuid4().hex[:6]}",
        specialty_id=specialty.id,
        room="Salle 9",
    )
    db_session.add(other_doctor)
    db_session.flush()
    ticket = _add_ticket(
        db_session,
        day_id=day.id,
        sequence=2401,
        patient_id=patient.id,
        doctor_id=other_doctor.id,
        specialty_id=specialty.id,
        status="APPELE",
    )

    response = client.patch(
        f"/tickets/{ticket.id}/status",
        headers=demo_tokens["DOCTOR"],  # doctor_a, not owner
        json={"status": "EN_CONSULTATION"},
    )

    assert response.status_code == 403
    assert response.json() == {"detail": "FORBIDDEN"}


def test_patch_ticket_status_happy_path_secretary_then_doctor(
    client: TestClient, db_session: Session, demo_tokens: dict[str, dict[str, str]]
) -> None:
    day = _create_day(db_session, status="OUVERTE", day_date=_free_date(db_session))
    _, doctor, specialty, patient = _get_demo(db_session)
    ticket = _add_ticket(
        db_session,
        day_id=day.id,
        sequence=2401,
        patient_id=patient.id,
        doctor_id=doctor.id,
        specialty_id=specialty.id,
        status="EN_ATTENTE",
    )

    # SECRETARY calls
    r1 = client.patch(
        f"/tickets/{ticket.id}/status",
        headers=demo_tokens["SECRETARY"],
        json={"status": "APPELE"},
    )
    assert r1.status_code == 200
    b1 = r1.json()
    assert set(b1.keys()) == {"ticket", "tickets"}
    assert b1["ticket"]["status"] == "APPELE"
    assert b1["ticket"]["calledAt"] is not None
    assert any(t["id"] == str(ticket.id) for t in b1["tickets"])

    # DOCTOR starts consultation
    r2 = client.patch(
        f"/tickets/{ticket.id}/status",
        headers=demo_tokens["DOCTOR"],
        json={"status": "EN_CONSULTATION"},
    )
    assert r2.status_code == 200
    b2 = r2.json()
    assert b2["ticket"]["status"] == "EN_CONSULTATION"
    assert b2["ticket"]["consultationStartedAt"] is not None

    # DOCTOR completes
    r3 = client.patch(
        f"/tickets/{ticket.id}/status",
        headers=demo_tokens["DOCTOR"],
        json={"status": "TERMINE"},
    )
    assert r3.status_code == 200
    b3 = r3.json()
    assert b3["ticket"]["status"] == "TERMINE"
    assert b3["ticket"]["completedAt"] is not None
    # response follows bootstrap visibility (secretary/doctor see open-day tickets)
    assert any(t["id"] == str(ticket.id) for t in b3["tickets"])


def test_patch_ticket_status_secretary_marks_absent(
    client: TestClient, db_session: Session, demo_tokens: dict[str, dict[str, str]]
) -> None:
    day = _create_day(db_session, status="OUVERTE", day_date=_free_date(db_session))
    _, doctor, specialty, patient = _get_demo(db_session)
    ticket = _add_ticket(
        db_session,
        day_id=day.id,
        sequence=2401,
        patient_id=patient.id,
        doctor_id=doctor.id,
        specialty_id=specialty.id,
        status="APPELE",
    )

    response = client.patch(
        f"/tickets/{ticket.id}/status",
        headers=demo_tokens["SECRETARY"],
        json={"status": "ABSENT"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["ticket"]["status"] == "ABSENT"
    assert body["ticket"]["absenceMarkedAt"] is not None


def test_patch_ticket_status_rejects_wrong_role_for_valid_transition(
    client: TestClient, db_session: Session, demo_tokens: dict[str, dict[str, str]]
) -> None:
    day = _create_day(db_session, status="OUVERTE", day_date=_free_date(db_session))
    _, doctor, specialty, patient = _get_demo(db_session)
    ticket = _add_ticket(
        db_session,
        day_id=day.id,
        sequence=2401,
        patient_id=patient.id,
        doctor_id=doctor.id,
        specialty_id=specialty.id,
        status="EN_ATTENTE",
    )

    # doctor cannot call (valid transition but wrong role -> 403 per domain)
    response = client.patch(
        f"/tickets/{ticket.id}/status",
        headers=demo_tokens["DOCTOR"],
        json={"status": "APPELE"},
    )
    assert response.status_code == 403
    assert response.json() == {"detail": "FORBIDDEN"}


def test_patch_ticket_status_consultation_in_progress_409(
    client: TestClient, db_session: Session, demo_tokens: dict[str, dict[str, str]]
) -> None:
    day = _create_day(db_session, status="OUVERTE", day_date=_free_date(db_session))
    _, doctor, specialty, patient = _get_demo(db_session)
    other = Patient(full_name=f"Autre {uuid.uuid4().hex[:6]}", phone="")
    db_session.add(other)
    db_session.flush()

    in_consult = _add_ticket(
        db_session,
        day_id=day.id,
        sequence=2401,
        patient_id=other.id,
        doctor_id=doctor.id,
        specialty_id=specialty.id,
        status="EN_CONSULTATION",
    )
    to_start = _add_ticket(
        db_session,
        day_id=day.id,
        sequence=2402,
        patient_id=patient.id,
        doctor_id=doctor.id,
        specialty_id=specialty.id,
        status="APPELE",
    )
    assert in_consult.id != to_start.id

    response = client.patch(
        f"/tickets/{to_start.id}/status",
        headers=demo_tokens["DOCTOR"],
        json={"status": "EN_CONSULTATION"},
    )

    assert response.status_code == 409
    assert response.json() == {"detail": "CONSULTATION_IN_PROGRESS"}


def test_patient_sees_estimate_accounting_for_other_patients_without_seeing_them(
    client: TestClient, db_session: Session, demo_tokens: dict[str, dict[str, str]]
) -> None:
    day = _create_day(db_session, status="OUVERTE", day_date=_free_date(db_session))
    _, doctor, specialty, patient = _get_demo(db_session)
    other = Patient(full_name=f"Autre {uuid.uuid4().hex[:6]}", phone="")
    db_session.add(other)
    db_session.flush()
    t0 = datetime(2026, 1, 1, 8, 0, tzinfo=UTC)
    # other patient is ahead (CONSULTATION = 20 min)
    _add_ticket(
        db_session,
        day_id=day.id,
        sequence=2401,
        patient_id=other.id,
        doctor_id=doctor.id,
        specialty_id=specialty.id,
        status="EN_ATTENTE",
        reason_key="CONSULTATION",
        created_at=t0,
    )
    mine = _add_ticket(
        db_session,
        day_id=day.id,
        sequence=2402,
        patient_id=patient.id,
        doctor_id=doctor.id,
        specialty_id=specialty.id,
        status="EN_ATTENTE",
        reason_key="CONTROLE",
        created_at=t0 + timedelta(minutes=1),
    )

    response = client.get("/tickets", headers=demo_tokens["PATIENT"])

    assert response.status_code == 200
    body = response.json()
    # patient sees only own ticket
    assert len(body["tickets"]) == 1
    ticket = body["tickets"][0]
    assert ticket["id"] == str(mine.id)
    assert ticket["patientsAhead"] == 1
    # but estimate accounts for the other patient's 20-min consultation
    server_time = datetime.fromisoformat(body["server_time"])
    expected = server_time + timedelta(minutes=20)
    assert datetime.fromisoformat(ticket["estimatedAt"]) == expected
    assert ticket["estimatedWaitMinutes"] == 20
    assert ticket["queueProgress"] is None


def test_estimates_change_when_patient_becomes_absent_and_when_urgency_arrives(
    client: TestClient, db_session: Session, demo_tokens: dict[str, dict[str, str]]
) -> None:
    day = _create_day(db_session, status="OUVERTE", day_date=_free_date(db_session))
    _, doctor, specialty, patient = _get_demo(db_session)
    other = Patient(full_name=f"Autre {uuid.uuid4().hex[:6]}", phone="")
    db_session.add(other)
    db_session.flush()
    t0 = datetime(2026, 1, 1, 8, 0, tzinfo=UTC)
    # other patient is ahead of demo patient (CONSULTATION = 20 min)
    other_ticket = _add_ticket(
        db_session,
        day_id=day.id,
        sequence=2401,
        patient_id=other.id,
        doctor_id=doctor.id,
        specialty_id=specialty.id,
        status="EN_ATTENTE",
        reason_key="CONSULTATION",
        created_at=t0,
    )
    _add_ticket(
        db_session,
        day_id=day.id,
        sequence=2402,
        patient_id=patient.id,
        doctor_id=doctor.id,
        specialty_id=specialty.id,
        status="EN_ATTENTE",
        reason_key="CONTROLE",
        created_at=t0 + timedelta(minutes=1),
    )

    r1 = client.get("/tickets", headers=demo_tokens["PATIENT"])
    assert r1.status_code == 200
    b1 = r1.json()
    mine1 = b1["tickets"][0]
    st1 = datetime.fromisoformat(b1["server_time"])
    assert datetime.fromisoformat(mine1["estimatedAt"]) == st1 + timedelta(minutes=20)
    assert mine1["estimatedWaitMinutes"] == 20

    # other patient becomes ABSENT -> demo patient moves up
    mark = client.patch(
        f"/tickets/{other_ticket.id}/status",
        headers=demo_tokens["SECRETARY"],
        json={"status": "ABSENT"},
    )
    assert mark.status_code == 200

    r2 = client.get("/tickets", headers=demo_tokens["PATIENT"])
    assert r2.status_code == 200
    b2 = r2.json()
    mine2 = b2["tickets"][0]
    st2 = datetime.fromisoformat(b2["server_time"])
    assert datetime.fromisoformat(mine2["estimatedAt"]) == st2
    assert mine2["estimatedWaitMinutes"] == 0
    assert mine2["patientsAhead"] == 0

    # an emergency arrives -> demo patient is pushed back (URGENCE = 10 min)
    urgent_patient = Patient(full_name=f"Urgent {uuid.uuid4().hex[:6]}", phone="")
    db_session.add(urgent_patient)
    db_session.flush()
    created = client.post(
        "/tickets",
        headers=demo_tokens["SECRETARY"],
        json={
            "doctorId": str(doctor.id),
            "patientId": str(urgent_patient.id),
            "reasonKey": "URGENCE",
        },
    )
    assert created.status_code == 201
    assert created.json()["ticket"]["isEmergency"] is True

    r3 = client.get("/tickets", headers=demo_tokens["PATIENT"])
    assert r3.status_code == 200
    b3 = r3.json()
    mine3 = b3["tickets"][0]
    st3 = datetime.fromisoformat(b3["server_time"])
    # urgency goes first; demo patient's wait includes 10-min urgency
    assert datetime.fromisoformat(mine3["estimatedAt"]) == st3 + timedelta(minutes=10)
    assert mine3["estimatedWaitMinutes"] == 10
    assert mine3["patientsAhead"] == 1


def test_closed_day_tickets_have_no_estimated_time(
    client: TestClient, db_session: Session, demo_tokens: dict[str, dict[str, str]]
) -> None:
    closed_day = _create_day(
        db_session, status="FERMEE", day_date=_free_date(db_session)
    )
    _, doctor, specialty, patient = _get_demo(db_session)
    _add_ticket(
        db_session,
        day_id=closed_day.id,
        sequence=2401,
        patient_id=patient.id,
        doctor_id=doctor.id,
        specialty_id=specialty.id,
        status="EN_ATTENTE",
        reason_key="CONSULTATION",
        created_at=datetime(2026, 1, 1, 8, 0, tzinfo=UTC),
    )

    response = client.get(
        f"/tickets?day_id={closed_day.id}", headers=demo_tokens["SECRETARY"]
    )

    assert response.status_code == 200
    body = response.json()
    assert len(body["tickets"]) == 1
    ticket = body["tickets"][0]
    assert ticket["status"] == "EN_ATTENTE"
    assert ticket["estimatedAt"] is None
    assert ticket["estimatedWaitMinutes"] is None
    assert ticket["queueProgress"] is None
    assert ticket["estimatedDurationMinutes"] == 20


def test_patch_ticket_delay_requires_auth(client: TestClient) -> None:
    response = client.patch(f"/tickets/{uuid.uuid4()}/delay", json={"delay_minutes": 5})
    assert response.status_code == 401


def test_patch_ticket_delay_rejects_patient_before_ticket_read(
    client: TestClient, db_session: Session, demo_tokens: dict[str, dict[str, str]]
) -> None:
    response = client.patch(
        f"/tickets/{uuid.uuid4()}/delay",
        headers=demo_tokens["PATIENT"],
        json={"delay_minutes": 5},
    )
    assert response.status_code == 403
    assert response.json() == {"detail": "FORBIDDEN"}


def test_patch_ticket_delay_unknown_ticket_404(
    client: TestClient, db_session: Session, demo_tokens: dict[str, dict[str, str]]
) -> None:
    _create_day(db_session, status="OUVERTE", day_date=_free_date(db_session))
    response = client.patch(
        f"/tickets/{uuid.uuid4()}/delay",
        headers=demo_tokens["SECRETARY"],
        json={"delay_minutes": 5},
    )
    assert response.status_code == 404
    assert response.json() == {"detail": "NOT_FOUND"}


def test_patch_ticket_delay_day_not_open_409(
    client: TestClient, db_session: Session, demo_tokens: dict[str, dict[str, str]]
) -> None:
    day = _create_day(db_session, status="FERMEE", day_date=_free_date(db_session))
    _, doctor, specialty, patient = _get_demo(db_session)
    ticket = _add_ticket(
        db_session,
        day_id=day.id,
        sequence=2401,
        patient_id=patient.id,
        doctor_id=doctor.id,
        specialty_id=specialty.id,
        status="EN_ATTENTE",
    )

    response = client.patch(
        f"/tickets/{ticket.id}/delay",
        headers=demo_tokens["SECRETARY"],
        json={"delay_minutes": 10},
    )
    assert response.status_code == 409
    assert response.json() == {"detail": "DAY_NOT_OPEN"}


def test_patch_ticket_delay_forbidden_when_doctor_not_owner(
    client: TestClient, db_session: Session, demo_tokens: dict[str, dict[str, str]]
) -> None:
    day = _create_day(db_session, status="OUVERTE", day_date=_free_date(db_session))
    _, _doctor_a, specialty, patient = _get_demo(db_session)
    other_doctor = Doctor(
        full_name=f"Dr Other {uuid.uuid4().hex[:6]}",
        specialty_id=specialty.id,
        room="Salle 9",
    )
    db_session.add(other_doctor)
    db_session.flush()
    ticket = _add_ticket(
        db_session,
        day_id=day.id,
        sequence=2401,
        patient_id=patient.id,
        doctor_id=other_doctor.id,
        specialty_id=specialty.id,
        status="EN_ATTENTE",
    )

    response = client.patch(
        f"/tickets/{ticket.id}/delay",
        headers=demo_tokens["DOCTOR"],  # doctor_a, not owner
        json={"delay_minutes": 10},
    )
    assert response.status_code == 403
    assert response.json() == {"detail": "FORBIDDEN"}


def test_patch_ticket_delay_not_delayable_409(
    client: TestClient, db_session: Session, demo_tokens: dict[str, dict[str, str]]
) -> None:
    day = _create_day(db_session, status="OUVERTE", day_date=_free_date(db_session))
    _, doctor, specialty, patient = _get_demo(db_session)
    ticket = _add_ticket(
        db_session,
        day_id=day.id,
        sequence=2401,
        patient_id=patient.id,
        doctor_id=doctor.id,
        specialty_id=specialty.id,
        status="TERMINE",
    )

    response = client.patch(
        f"/tickets/{ticket.id}/delay",
        headers=demo_tokens["SECRETARY"],
        json={"delay_minutes": 10},
    )
    assert response.status_code == 409
    assert response.json() == {"detail": "TICKET_NOT_DELAYABLE"}


def test_patch_ticket_delay_rejects_out_of_range_and_bad_body(
    client: TestClient, db_session: Session, demo_tokens: dict[str, dict[str, str]]
) -> None:
    day = _create_day(db_session, status="OUVERTE", day_date=_free_date(db_session))
    _, doctor, specialty, patient = _get_demo(db_session)
    ticket = _add_ticket(
        db_session,
        day_id=day.id,
        sequence=2401,
        patient_id=patient.id,
        doctor_id=doctor.id,
        specialty_id=specialty.id,
        status="EN_ATTENTE",
    )

    for body in ({"delay_minutes": -1}, {"delay_minutes": 121}, {"delayMinutes": 10}):
        response = client.patch(
            f"/tickets/{ticket.id}/delay",
            headers=demo_tokens["SECRETARY"],
            json=body,
        )
        assert response.status_code == 422, body


def test_patch_ticket_delay_shifts_following_patients_and_is_total(
    client: TestClient, db_session: Session, demo_tokens: dict[str, dict[str, str]]
) -> None:
    day = _create_day(db_session, status="OUVERTE", day_date=_free_date(db_session))
    _, doctor, specialty, patient = _get_demo(db_session)
    other = Patient(full_name=f"Autre {uuid.uuid4().hex[:6]}", phone="")
    db_session.add(other)
    db_session.flush()
    t0 = datetime(2026, 1, 1, 8, 0, tzinfo=UTC)
    # A (patient) is ahead, CONTROLE = 10 min. B (other) is behind.
    a = _add_ticket(
        db_session,
        day_id=day.id,
        sequence=2401,
        patient_id=patient.id,
        doctor_id=doctor.id,
        specialty_id=specialty.id,
        status="EN_ATTENTE",
        reason_key="CONTROLE",
        created_at=t0,
    )
    b = _add_ticket(
        db_session,
        day_id=day.id,
        sequence=2402,
        patient_id=other.id,
        doctor_id=doctor.id,
        specialty_id=specialty.id,
        status="EN_ATTENTE",
        reason_key="CONSULTATION",
        created_at=t0 + timedelta(minutes=1),
    )

    before = client.get("/tickets", headers=demo_tokens["SECRETARY"])
    assert before.status_code == 200
    body_before = before.json()
    b_before = next(t for t in body_before["tickets"] if t["id"] == str(b.id))
    st_before = datetime.fromisoformat(body_before["server_time"])
    # no delay: B starts after A's 10-min CONTROLE
    assert datetime.fromisoformat(b_before["estimatedAt"]) == st_before + timedelta(
        minutes=10
    )

    # set delay to 10 (total)
    r1 = client.patch(
        f"/tickets/{a.id}/delay",
        headers=demo_tokens["SECRETARY"],
        json={"delay_minutes": 10},
    )
    assert r1.status_code == 200
    body1 = r1.json()
    assert set(body1.keys()) == {"ticket", "tickets"}
    assert body1["ticket"]["id"] == str(a.id)
    assert body1["ticket"]["delayMinutes"] == 10
    next(t for t in body1["tickets"] if t["id"] == str(b.id))
    datetime.fromisoformat(
        client.get("/tickets", headers=demo_tokens["SECRETARY"]).json()["server_time"]
    )
    # re-read via GET for stable server_time comparison
    after1 = client.get("/tickets", headers=demo_tokens["SECRETARY"])
    assert after1.status_code == 200
    ab1 = after1.json()
    b_after1 = next(t for t in ab1["tickets"] if t["id"] == str(b.id))
    st_after1 = datetime.fromisoformat(ab1["server_time"])
    # A now takes 10 (base) + 10 (delay) = 20 min
    assert datetime.fromisoformat(b_after1["estimatedAt"]) == st_after1 + timedelta(
        minutes=20
    )
    a_after1 = next(t for t in ab1["tickets"] if t["id"] == str(a.id))
    assert a_after1["delayMinutes"] == 10

    # set delay to 20 (TOTAL replacement, not +20)
    r2 = client.patch(
        f"/tickets/{a.id}/delay",
        headers=demo_tokens["SECRETARY"],
        json={"delay_minutes": 20},
    )
    assert r2.status_code == 200
    body2 = r2.json()
    assert body2["ticket"]["delayMinutes"] == 20

    after2 = client.get("/tickets", headers=demo_tokens["SECRETARY"])
    assert after2.status_code == 200
    ab2 = after2.json()
    b_after2 = next(t for t in ab2["tickets"] if t["id"] == str(b.id))
    st_after2 = datetime.fromisoformat(ab2["server_time"])
    # A now takes 10 (base) + 20 (delay) = 30 min total; NOT 40
    assert datetime.fromisoformat(b_after2["estimatedAt"]) == st_after2 + timedelta(
        minutes=30
    )
    a_after2 = next(t for t in ab2["tickets"] if t["id"] == str(a.id))
    assert a_after2["delayMinutes"] == 20


def test_patch_ticket_delay_doctor_owner_can_delay(
    client: TestClient, db_session: Session, demo_tokens: dict[str, dict[str, str]]
) -> None:
    day = _create_day(db_session, status="OUVERTE", day_date=_free_date(db_session))
    _, doctor, specialty, patient = _get_demo(db_session)
    ticket = _add_ticket(
        db_session,
        day_id=day.id,
        sequence=2401,
        patient_id=patient.id,
        doctor_id=doctor.id,
        specialty_id=specialty.id,
        status="EN_CONSULTATION",
    )

    response = client.patch(
        f"/tickets/{ticket.id}/delay",
        headers=demo_tokens["DOCTOR"],  # owner
        json={"delay_minutes": 15},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["ticket"]["delayMinutes"] == 15
    assert body["ticket"]["status"] == "EN_CONSULTATION"
