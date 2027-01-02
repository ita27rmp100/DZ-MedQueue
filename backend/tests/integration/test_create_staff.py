"""Integration tests for staff account creation (real test DB, rollback)."""

from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import verify_password
from app.models import Doctor, Specialty
from scripts import create_staff

pytestmark = pytest.mark.usefixtures("real_test_database_url")


def _create_doctor(
    db_session: Session, *, full_name: str = "Dr. Integration", code: str = "MGI"
) -> Doctor:
    specialty = Specialty(
        code=code,
        name_fr="Médecine Générale Intégration",
        name_ar="طب عام",
        default_reason="CONSULTATION",
        default_duration_minutes=20,
    )
    doctor = Doctor(full_name=full_name, specialty=specialty, room="Salle T1")
    db_session.add(specialty)
    db_session.add(doctor)
    db_session.flush()
    return doctor


def test_create_secretary_account_can_login_and_me(
    client: TestClient, db_session: Session
) -> None:
    email = f"secretary.{uuid.uuid4().hex[:8]}@medqueue.dz"
    password = "secret123"

    user = create_staff.create_staff_account(
        db_session,
        role="SECRETARY",
        email=email,
        password=password,
        full_name="Secrétaire Test",
    )
    db_session.commit()

    assert user.role == "SECRETARY"
    assert user.doctor_id is None
    assert user.patient_id is None
    assert verify_password(password, user.password_hash)

    login = client.post("/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200
    body = login.json()
    assert body["token_type"] == "bearer"
    assert body["user"]["email"] == email
    assert body["user"]["role"] == "SECRETARY"
    assert body["user"]["doctorId"] is None
    assert body["user"]["patientId"] is None
    assert "password_hash" not in str(body)

    me = client.get(
        "/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"}
    )
    assert me.status_code == 200
    assert me.json()["user"] == body["user"]


def test_create_doctor_account_links_doctor_and_can_login(
    client: TestClient, db_session: Session
) -> None:
    doctor = _create_doctor(db_session, full_name="Dr. Lien Test", code="LNK")
    email = f"doctor.{uuid.uuid4().hex[:8]}@medqueue.dz"
    password = "doctor123"

    user = create_staff.create_staff_account(
        db_session,
        role="DOCTOR",
        email=email,
        password=password,
        doctor_id=doctor.id,
    )
    db_session.commit()

    assert user.role == "DOCTOR"
    assert user.doctor_id == doctor.id
    assert user.patient_id is None
    assert user.full_name == doctor.full_name

    login = client.post("/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200
    body = login.json()
    assert body["user"]["role"] == "DOCTOR"
    assert body["user"]["doctorId"] == str(doctor.id)
    assert body["user"]["fullName"] == doctor.full_name

    me = client.get(
        "/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"}
    )
    assert me.status_code == 200
    assert me.json()["user"]["doctorId"] == str(doctor.id)


def test_list_doctors_without_account_excludes_linked_doctor(
    db_session: Session,
) -> None:
    doctor = _create_doctor(db_session, full_name="Dr. Sans Compte", code="NOL")
    linked = _create_doctor(db_session, full_name="Dr. Avec Compte", code="HAS")

    create_staff.create_staff_account(
        db_session,
        role="DOCTOR",
        email=f"linked.{uuid.uuid4().hex[:8]}@medqueue.dz",
        password="doctor123",
        doctor_id=linked.id,
    )
    db_session.flush()

    available = create_staff.list_doctors_without_account(db_session)
    ids = {d.id for d in available}

    assert doctor.id in ids
    assert linked.id not in ids


def test_refuses_doctor_already_linked(db_session: Session) -> None:
    doctor = _create_doctor(db_session, full_name="Dr. Déjà Lié", code="DUP")
    create_staff.create_staff_account(
        db_session,
        role="DOCTOR",
        email=f"first.{uuid.uuid4().hex[:8]}@medqueue.dz",
        password="doctor123",
        doctor_id=doctor.id,
    )
    db_session.flush()

    with pytest.raises(create_staff.StaffCreationError, match="déjà lié"):
        create_staff.create_staff_account(
            db_session,
            role="DOCTOR",
            email=f"second.{uuid.uuid4().hex[:8]}@medqueue.dz",
            password="doctor123",
            doctor_id=doctor.id,
        )


def test_refuses_duplicate_email(db_session: Session) -> None:
    email = f"dup.{uuid.uuid4().hex[:8]}@medqueue.dz"
    create_staff.create_staff_account(
        db_session,
        role="SECRETARY",
        email=email,
        password="secret123",
        full_name="Première",
    )
    db_session.flush()

    with pytest.raises(create_staff.StaffCreationError, match="existe déjà"):
        create_staff.create_staff_account(
            db_session,
            role="SECRETARY",
            email=email.upper(),
            password="secret456",
            full_name="Deuxième",
        )


def test_register_still_creates_patient_only(
    client: TestClient, db_session: Session
) -> None:
    # /auth/register unchanged: creates PATIENT only
    email = f"patient.{uuid.uuid4().hex[:8]}@medqueue.dz"
    response = client.post(
        "/auth/register",
        json={
            "fullName": "Nouveau Patient",
            "email": email,
            "password": "patient123",
            "phone": "",
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["user"]["role"] == "PATIENT"
    assert body["user"]["patientId"] is not None
    assert body["user"]["doctorId"] is None
