"""Integration tests for /consultation-days on the real test database.

All data is created inside db_session's outer transaction, which is rolled back
at teardown. Any pre-existing open day is neutralized only in that transaction.
"""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import ConsultationDay, Doctor, Patient, Specialty, Ticket
from app.repositories import user_repository
from scripts import seed

pytestmark = pytest.mark.usefixtures("real_test_database_url", "isolated_days")


@pytest.fixture
def isolated_days(db_session: Session) -> None:
    """Neutralize any committed open day inside the rollback-only transaction."""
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
    client: TestClient,
    headers: dict[str, str],
    db_session: Session,
    day_date: date | None = None,
) -> dict[str, Any]:
    target = day_date or _free_date(db_session)
    response = client.post(
        "/consultation-days", json={"date": target.isoformat()}, headers=headers
    )
    assert response.status_code == 201
    return response.json()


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
) -> None:
    db_session.add(
        Ticket(
            day_id=day_id,
            sequence=sequence,
            patient_id=patient_id,
            doctor_id=doctor_id,
            specialty_id=specialty_id,
            status=status,
            reason_key=reason_key,
            delay_minutes=0,
        )
    )


def _stats_for(
    client: TestClient, headers: dict[str, str], day_id: str
) -> dict[str, int]:
    response = client.get("/consultation-days", headers=headers)
    assert response.status_code == 200
    days = [day for day in response.json() if day["id"] == day_id]
    assert len(days) == 1
    return days[0]["stats"]


def test_create_open_close_lifecycle(
    client: TestClient, db_session: Session, demo_tokens: dict[str, dict[str, str]]
) -> None:
    secretary = demo_tokens["SECRETARY"]
    target = _free_date(db_session)

    created = client.post(
        "/consultation-days", json={"date": target.isoformat()}, headers=secretary
    )
    assert created.status_code == 201
    body = created.json()
    day_id = uuid.UUID(body["id"])
    assert set(body) == {
        "id",
        "date",
        "status",
        "openedAt",
        "closedAt",
        "openedBy",
        "label",
        "stats",
    }
    assert body["date"] == target.isoformat()
    assert body["status"] == "PLANIFIEE"
    assert body["label"] == "Journée planifiée"
    assert body["openedAt"] is None
    assert body["closedAt"] is None
    assert body["openedBy"] is None
    assert body["stats"] == {
        "total": 0,
        "waiting": 0,
        "called": 0,
        "inConsultation": 0,
        "completed": 0,
        "absent": 0,
    }

    day = db_session.get(ConsultationDay, day_id)
    assert day is not None and day.status == "PLANIFIEE"
    assert day.opened_at is None and day.closed_at is None and day.opened_by is None

    opened = client.post(f"/consultation-days/{day_id}/open", headers=secretary)
    assert opened.status_code == 200
    opened_body = opened.json()
    assert opened_body["status"] == "OUVERTE"
    assert opened_body["label"] == "Journée en cours"
    assert opened_body["openedAt"] is not None
    assert opened_body["closedAt"] is None
    user = user_repository.get_by_email_lower(db_session, "secretariat@medqueue.dz")
    assert user is not None and opened_body["openedBy"] == str(user.id)
    db_session.refresh(day)
    assert day.status == "OUVERTE"
    assert day.opened_by == user.id and day.opened_at is not None

    closed = client.post(f"/consultation-days/{day_id}/close", headers=secretary)
    assert closed.status_code == 200
    closed_body = closed.json()
    assert closed_body["status"] == "FERMEE"
    assert closed_body["label"] == "Journée clôturée"
    assert closed_body["closedAt"] is not None
    assert closed_body["openedAt"] == opened_body["openedAt"]
    assert closed_body["openedBy"] == opened_body["openedBy"]
    db_session.refresh(day)
    assert day.status == "FERMEE" and day.closed_at is not None
    assert day.opened_by == user.id


def test_get_consultation_days_is_ordered_and_readable_by_all_roles(
    client: TestClient, db_session: Session, demo_tokens: dict[str, dict[str, str]]
) -> None:
    earlier = _free_date(db_session)
    later = earlier + timedelta(days=1)
    first = _create_day(client, demo_tokens["SECRETARY"], db_session, earlier)
    second = _create_day(client, demo_tokens["SECRETARY"], db_session, later)

    for role in ("SECRETARY", "DOCTOR", "PATIENT"):
        response = client.get("/consultation-days", headers=demo_tokens[role])
        assert response.status_code == 200
        ids = [day["id"] for day in response.json()]
        assert ids.index(second["id"]) < ids.index(first["id"])


def test_create_duplicate_date_returns_409(
    client: TestClient, db_session: Session, demo_tokens: dict[str, dict[str, str]]
) -> None:
    secretary = demo_tokens["SECRETARY"]
    target = _free_date(db_session)
    assert (
        client.post(
            "/consultation-days", json={"date": target.isoformat()}, headers=secretary
        ).status_code
        == 201
    )

    duplicate = client.post(
        "/consultation-days", json={"date": target.isoformat()}, headers=secretary
    )
    assert duplicate.status_code == 409
    assert duplicate.json() == {"detail": "DAY_ALREADY_EXISTS"}
    days = db_session.scalars(
        select(ConsultationDay).where(ConsultationDay.date == target)
    ).all()
    assert len(days) == 1


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/consultation-days"),
        ("POST", "/consultation-days"),
        ("POST", "/consultation-days/00000000-0000-0000-0000-000000000000/open"),
        ("POST", "/consultation-days/00000000-0000-0000-0000-000000000000/close"),
    ],
)
def test_missing_token_returns_401(client: TestClient, method: str, path: str) -> None:
    kwargs: dict[str, Any] = {}
    if method == "POST" and path == "/consultation-days":
        kwargs["json"] = {"date": "2099-01-01"}
    response = client.request(method, path, **kwargs)
    assert response.status_code == 401
    assert response.json() == {"detail": "UNAUTHORIZED"}


@pytest.mark.parametrize("role", ["PATIENT", "DOCTOR"])
def test_non_secretary_cannot_create_open_or_close(
    client: TestClient,
    db_session: Session,
    demo_tokens: dict[str, dict[str, str]],
    role: str,
) -> None:
    day = _create_day(client, demo_tokens["SECRETARY"], db_session)
    headers = demo_tokens[role]

    created = client.post(
        "/consultation-days",
        json={"date": _free_date(db_session).isoformat()},
        headers=headers,
    )
    opened = client.post(f"/consultation-days/{day['id']}/open", headers=headers)
    closed = client.post(f"/consultation-days/{day['id']}/close", headers=headers)

    assert created.status_code == 403
    assert opened.status_code == 403
    assert closed.status_code == 403
    assert created.json() == opened.json() == closed.json() == {"detail": "FORBIDDEN"}
    day_row = db_session.get(ConsultationDay, uuid.UUID(day["id"]))
    assert day_row is not None
    db_session.refresh(day_row)
    assert day_row.status == "PLANIFIEE"


@pytest.mark.parametrize("action", ["open", "close"])
def test_unknown_day_returns_404(
    client: TestClient, demo_tokens: dict[str, dict[str, str]], action: str
) -> None:
    response = client.post(
        f"/consultation-days/{uuid.uuid4()}/{action}",
        headers=demo_tokens["SECRETARY"],
    )
    assert response.status_code == 404
    assert response.json() == {"detail": "NOT_FOUND"}


def test_double_open_returns_409_day_already_open(
    client: TestClient,
    db_session: Session,
    demo_tokens: dict[str, dict[str, str]],
) -> None:
    secretary = demo_tokens["SECRETARY"]
    day = _create_day(client, secretary, db_session)
    assert (
        client.post(
            f"/consultation-days/{day['id']}/open", headers=secretary
        ).status_code
        == 200
    )

    again = client.post(f"/consultation-days/{day['id']}/open", headers=secretary)
    assert again.status_code == 409
    assert again.json() == {"detail": "DAY_ALREADY_OPEN"}


def test_opening_second_day_while_one_is_open_returns_409(
    client: TestClient, db_session: Session, demo_tokens: dict[str, dict[str, str]]
) -> None:
    secretary = demo_tokens["SECRETARY"]
    first = _create_day(client, secretary, db_session)
    second = _create_day(client, secretary, db_session)
    assert (
        client.post(
            f"/consultation-days/{first['id']}/open", headers=secretary
        ).status_code
        == 200
    )

    response = client.post(f"/consultation-days/{second['id']}/open", headers=secretary)
    assert response.status_code == 409
    assert response.json() == {"detail": "DAY_ALREADY_OPEN"}
    second_row = db_session.get(ConsultationDay, uuid.UUID(second["id"]))
    assert second_row is not None
    assert second_row.status == "PLANIFIEE" and second_row.opened_by is None


def test_database_partial_unique_index_prevents_two_open_days(
    client: TestClient, db_session: Session, demo_tokens: dict[str, dict[str, str]]
) -> None:
    secretary = demo_tokens["SECRETARY"]
    first = _create_day(client, secretary, db_session)
    second = _create_day(client, secretary, db_session)
    assert (
        client.post(
            f"/consultation-days/{first['id']}/open", headers=secretary
        ).status_code
        == 200
    )

    with pytest.raises(IntegrityError) as exc_info:
        db_session.execute(
            update(ConsultationDay)
            .where(ConsultationDay.id == uuid.UUID(second["id"]))
            .values(status="OUVERTE", opened_at=func.now())
        )
        db_session.flush()
    assert exc_info.value.orig.diag.constraint_name == "uq_one_open_day"  # type: ignore[attr-defined]
    db_session.rollback()


def test_close_non_open_day_and_second_close_return_409(
    client: TestClient,
    db_session: Session,
    demo_tokens: dict[str, dict[str, str]],
) -> None:
    secretary = demo_tokens["SECRETARY"]
    day = _create_day(client, secretary, db_session)

    planned = client.post(f"/consultation-days/{day['id']}/close", headers=secretary)
    assert planned.status_code == 409
    assert planned.json() == {"detail": "DAY_NOT_OPEN"}

    assert (
        client.post(
            f"/consultation-days/{day['id']}/open", headers=secretary
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/consultation-days/{day['id']}/close", headers=secretary
        ).status_code
        == 200
    )
    again = client.post(f"/consultation-days/{day['id']}/close", headers=secretary)
    assert again.status_code == 409
    assert again.json() == {"detail": "DAY_NOT_OPEN"}


def test_reopening_closed_day_returns_409_day_closed(
    client: TestClient,
    db_session: Session,
    demo_tokens: dict[str, dict[str, str]],
) -> None:
    secretary = demo_tokens["SECRETARY"]
    day = _create_day(client, secretary, db_session)
    assert (
        client.post(
            f"/consultation-days/{day['id']}/open", headers=secretary
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/consultation-days/{day['id']}/close", headers=secretary
        ).status_code
        == 200
    )

    reopened = client.post(f"/consultation-days/{day['id']}/open", headers=secretary)
    assert reopened.status_code == 409
    assert reopened.json() == {"detail": "DAY_CLOSED"}


def test_invalid_date_and_uuid_return_422(
    client: TestClient, demo_tokens: dict[str, dict[str, str]]
) -> None:
    secretary = demo_tokens["SECRETARY"]
    assert (
        client.post(
            "/consultation-days", json={"date": "2026-02-30"}, headers=secretary
        ).status_code
        == 422
    )
    assert (
        client.post("/consultation-days", json={}, headers=secretary).status_code == 422
    )
    assert (
        client.post("/consultation-days/not-a-uuid/open", headers=secretary).status_code
        == 422
    )


def test_stats_are_filtered_by_role_with_real_tickets(
    client: TestClient, db_session: Session, demo_tokens: dict[str, dict[str, str]]
) -> None:
    secretary = demo_tokens["SECRETARY"]
    day = _create_day(client, secretary, db_session)
    day_id = uuid.UUID(day["id"])
    assert (
        client.post(f"/consultation-days/{day_id}/open", headers=secretary).status_code
        == 200
    )

    dr_amine = db_session.scalar(
        select(Doctor).where(Doctor.full_name == "Dr. Amine Benali")
    )
    dr_salma = db_session.scalar(
        select(Doctor).where(Doctor.full_name == "Dr. Salma Haddad")
    )
    specialty = db_session.scalar(select(Specialty).where(Specialty.code == "MG"))
    patient_user = user_repository.get_by_email_lower(db_session, "patient@medqueue.dz")
    assert dr_amine is not None and dr_salma is not None and specialty is not None
    assert patient_user is not None and patient_user.patient_id is not None
    yasmine_id = patient_user.patient_id

    registered = client.post(
        "/auth/register",
        json={
            "fullName": "Deuxième Patient",
            "email": f"patient.{uuid.uuid4().hex[:10]}@medqueue.dz",
            "password": "patient123",
        },
    )
    assert registered.status_code == 201
    p2_id = uuid.UUID(registered.json()["user"]["patientId"])
    p2_headers = {"Authorization": f"Bearer {registered.json()['access_token']}"}
    p3 = Patient(full_name=f"Troisième Patient {uuid.uuid4().hex[:8]}")
    db_session.add(p3)
    db_session.flush()

    tickets = [
        (yasmine_id, dr_amine.id, "EN_ATTENTE", "CONSULTATION"),
        (yasmine_id, dr_amine.id, "TERMINE", "CONSULTATION"),
        (yasmine_id, dr_salma.id, "ABSENT", "CONTROLE"),
        (p2_id, dr_amine.id, "EN_CONSULTATION", "CONSULTATION"),
        (p2_id, dr_salma.id, "TERMINE", "CONTROLE"),
        (p3.id, dr_salma.id, "APPELE", "CONTROLE"),
    ]
    for sequence, (patient_id, doctor_id, status, reason) in enumerate(
        tickets, start=1
    ):
        _add_ticket(
            db_session,
            day_id=day_id,
            sequence=sequence,
            patient_id=patient_id,
            doctor_id=doctor_id,
            specialty_id=specialty.id,
            status=status,
            reason_key=reason,
        )
    db_session.flush()

    assert _stats_for(client, secretary, day["id"]) == {
        "total": 6,
        "waiting": 1,
        "called": 1,
        "inConsultation": 1,
        "completed": 2,
        "absent": 1,
    }
    assert _stats_for(client, demo_tokens["DOCTOR"], day["id"]) == {
        "total": 3,
        "waiting": 1,
        "called": 0,
        "inConsultation": 1,
        "completed": 1,
        "absent": 0,
    }
    assert _stats_for(client, demo_tokens["PATIENT"], day["id"]) == {
        "total": 3,
        "waiting": 1,
        "called": 0,
        "inConsultation": 0,
        "completed": 1,
        "absent": 1,
    }
    assert _stats_for(client, p2_headers, day["id"]) == {
        "total": 2,
        "waiting": 0,
        "called": 0,
        "inConsultation": 1,
        "completed": 1,
        "absent": 0,
    }

    # Day has an in-progress consultation: close must be refused with no changes.
    closed = client.post(f"/consultation-days/{day_id}/close", headers=secretary)
    assert closed.status_code == 409
    assert closed.json() == {"detail": "DAY_HAS_CONSULTATION_IN_PROGRESS"}
    day_row = db_session.get(ConsultationDay, day_id)
    assert day_row is not None
    db_session.refresh(day_row)
    assert day_row.status == "OUVERTE"
    assert day_row.closed_at is None


def test_close_day_marks_waiting_and_called_absent_atomically(
    client: TestClient, db_session: Session, demo_tokens: dict[str, dict[str, str]]
) -> None:
    secretary = demo_tokens["SECRETARY"]
    day = _create_day(client, secretary, db_session)
    day_id = uuid.UUID(day["id"])
    assert (
        client.post(f"/consultation-days/{day_id}/open", headers=secretary).status_code
        == 200
    )

    dr_amine = db_session.scalar(
        select(Doctor).where(Doctor.full_name == "Dr. Amine Benali")
    )
    dr_salma = db_session.scalar(
        select(Doctor).where(Doctor.full_name == "Dr. Salma Haddad")
    )
    specialty = db_session.scalar(select(Specialty).where(Specialty.code == "MG"))
    patient_user = user_repository.get_by_email_lower(db_session, "patient@medqueue.dz")
    assert dr_amine is not None and dr_salma is not None and specialty is not None
    assert patient_user is not None and patient_user.patient_id is not None
    p1 = patient_user.patient_id
    p2 = Patient(full_name=f"P2 {uuid.uuid4().hex[:8]}")
    p3 = Patient(full_name=f"P3 {uuid.uuid4().hex[:8]}")
    p4 = Patient(full_name=f"P4 {uuid.uuid4().hex[:8]}")
    db_session.add_all([p2, p3, p4])
    db_session.flush()

    waiting = Ticket(
        day_id=day_id,
        sequence=1,
        patient_id=p1,
        doctor_id=dr_amine.id,
        specialty_id=specialty.id,
        status="EN_ATTENTE",
        reason_key="CONSULTATION",
        delay_minutes=0,
    )
    called = Ticket(
        day_id=day_id,
        sequence=2,
        patient_id=p2.id,
        doctor_id=dr_amine.id,
        specialty_id=specialty.id,
        status="APPELE",
        reason_key="CONSULTATION",
        delay_minutes=0,
    )
    done = Ticket(
        day_id=day_id,
        sequence=3,
        patient_id=p3.id,
        doctor_id=dr_salma.id,
        specialty_id=specialty.id,
        status="TERMINE",
        reason_key="CONTROLE",
        delay_minutes=0,
    )
    already_absent = Ticket(
        day_id=day_id,
        sequence=4,
        patient_id=p4.id,
        doctor_id=dr_salma.id,
        specialty_id=specialty.id,
        status="ABSENT",
        reason_key="CONTROLE",
        delay_minutes=0,
        absence_marked_at=None,
    )
    db_session.add_all([waiting, called, done, already_absent])
    db_session.flush()

    closed = client.post(f"/consultation-days/{day_id}/close", headers=secretary)
    assert closed.status_code == 200
    body = closed.json()
    assert body["status"] == "FERMEE"
    assert body["closedAt"] is not None

    db_session.refresh(waiting)
    db_session.refresh(called)
    db_session.refresh(done)
    db_session.refresh(already_absent)
    day_row = db_session.get(ConsultationDay, day_id)
    assert day_row is not None

    assert waiting.status == "ABSENT"
    assert waiting.absence_marked_at is not None
    assert called.status == "ABSENT"
    assert called.absence_marked_at is not None
    assert waiting.absence_marked_at == called.absence_marked_at == day_row.closed_at
    assert done.status == "TERMINE"
    assert done.absence_marked_at is None
    assert already_absent.status == "ABSENT"
    # untouched (was already ABSENT, we did not rewrite it)
    assert already_absent.absence_marked_at is None
    assert day_row.status == "FERMEE"

    # stats reflect the bulk change
    assert body["stats"]["absent"] == 3
    assert body["stats"]["waiting"] == 0
    assert body["stats"]["called"] == 0
    assert body["stats"]["completed"] == 1


def test_close_day_refuses_when_consultation_in_progress_without_changes(
    client: TestClient, db_session: Session, demo_tokens: dict[str, dict[str, str]]
) -> None:
    secretary = demo_tokens["SECRETARY"]
    doctor_headers = demo_tokens["DOCTOR"]
    day = _create_day(client, secretary, db_session)
    day_id = day["id"]
    assert (
        client.post(f"/consultation-days/{day_id}/open", headers=secretary).status_code
        == 200
    )

    # Create two tickets via API (committed) so a service rollback on the refused
    # close does not erase them.
    dr_amine = db_session.scalar(
        select(Doctor).where(Doctor.full_name == "Dr. Amine Benali")
    )
    assert dr_amine is not None

    registered = client.post(
        "/auth/register",
        json={
            "fullName": "Patient Close Test",
            "email": f"close.{uuid.uuid4().hex[:10]}@medqueue.dz",
            "password": "patient123",
        },
    )
    assert registered.status_code == 201
    p2_id = registered.json()["user"]["patientId"]

    t1 = client.post(
        "/tickets",
        headers=demo_tokens["PATIENT"],
        json={"doctorId": str(dr_amine.id), "reasonKey": "CONSULTATION"},
    )
    assert t1.status_code == 201
    t1_id = t1.json()["ticket"]["id"]

    t2 = client.post(
        "/tickets",
        headers=secretary,
        json={
            "doctorId": str(dr_amine.id),
            "reasonKey": "CONSULTATION",
            "patientId": p2_id,
        },
    )
    assert t2.status_code == 201
    t2_id = t2.json()["ticket"]["id"]

    # Move t1 to EN_CONSULTATION (t2 remains EN_ATTENTE)
    assert (
        client.patch(
            f"/tickets/{t1_id}/status", headers=secretary, json={"status": "APPELE"}
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/tickets/{t1_id}/status",
            headers=doctor_headers,
            json={"status": "EN_CONSULTATION"},
        ).status_code
        == 200
    )

    response = client.post(f"/consultation-days/{day_id}/close", headers=secretary)
    assert response.status_code == 409
    assert response.json() == {"detail": "DAY_HAS_CONSULTATION_IN_PROGRESS"}

    # No changes applied: day still open, tickets unchanged.
    db_session.expire_all()
    day_row = db_session.get(ConsultationDay, uuid.UUID(day_id))
    assert day_row is not None
    assert day_row.status == "OUVERTE"
    assert day_row.closed_at is None

    t1_row = db_session.get(Ticket, uuid.UUID(t1_id))
    t2_row = db_session.get(Ticket, uuid.UUID(t2_id))
    assert t1_row is not None and t2_row is not None
    assert t1_row.status == "EN_CONSULTATION"
    assert t2_row.status == "EN_ATTENTE"
    assert t2_row.absence_marked_at is None
