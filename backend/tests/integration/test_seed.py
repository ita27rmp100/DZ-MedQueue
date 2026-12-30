"""Integration tests for the idempotent seed on the real test database.

Every write happens inside db_session's outer transaction, which is rolled back
at teardown. Existing rows (if any) never break the assertions.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import hash_password, verify_password
from app.models import Doctor, Patient, Specialty, User
from app.repositories import user_repository
from scripts import seed

pytestmark = pytest.mark.usefixtures("real_test_database_url")


def _counts(db_session: Session) -> dict[str, int]:
    return {
        "specialties": db_session.scalar(select(func.count()).select_from(Specialty))
        or 0,
        "doctors": db_session.scalar(select(func.count()).select_from(Doctor)) or 0,
        "users": db_session.scalar(select(func.count()).select_from(User)) or 0,
        "patients": db_session.scalar(select(func.count()).select_from(Patient)) or 0,
    }


def test_seed_is_idempotent_and_demo_accounts_can_login(
    client: TestClient, db_session: Session
) -> None:
    before = _counts(db_session)

    first = seed.seed_database(db_session)
    after_first = _counts(db_session)
    second = seed.seed_database(db_session)
    after_second = _counts(db_session)

    assert after_first == after_second
    assert after_second["specialties"] == len(seed.load_specialties_csv())
    assert after_second["doctors"] >= before["doctors"] + first.doctors_inserted
    assert after_second["users"] >= before["users"] + first.users_inserted
    assert after_second["patients"] >= before["patients"] + first.patients_inserted

    assert (
        first.specialties_inserted + first.specialties_existing
        == after_first["specialties"]
    )
    assert first.doctors_inserted + first.doctors_existing == after_first["doctors"]
    assert first.users_inserted + first.users_existing == after_first["users"]
    assert second.specialties_inserted == 0
    assert second.doctors_inserted == 0
    assert second.users_inserted == 0
    assert second.patients_inserted == 0
    assert second.specialties_existing == after_first["specialties"]
    assert second.doctors_existing == after_first["doctors"]
    assert second.users_existing == after_first["users"]

    for account in seed.DEMO_ACCOUNTS:
        user = user_repository.get_by_email_lower(db_session, account.email)
        assert user is not None
        assert user.role == account.role
        assert user.full_name == account.full_name
        assert verify_password(account.password, user.password_hash) is True
        assert user.password_hash != account.password

        response = client.post(
            "/auth/login", json={"email": account.email, "password": account.password}
        )
        assert response.status_code == 200
        body = response.json()
        assert body["token_type"] == "bearer"
        assert body["user"]["email"] == account.email
        assert body["user"]["role"] == account.role
        assert "password_hash" not in str(body)
        assert "passwordHash" not in str(body)

        me = client.get(
            "/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"}
        )
        assert me.status_code == 200
        assert me.json()["user"] == body["user"]

    doctor_user = user_repository.get_by_email_lower(db_session, "docteur@medqueue.dz")
    assert doctor_user is not None and doctor_user.doctor_id is not None
    doctor = db_session.get(Doctor, doctor_user.doctor_id)
    assert doctor is not None and doctor.full_name == "Dr. Amine Benali"
    specialty = db_session.get(Specialty, doctor.specialty_id)
    assert specialty is not None and specialty.code == "MG"

    patient_user = user_repository.get_by_email_lower(db_session, "patient@medqueue.dz")
    assert patient_user is not None and patient_user.patient_id is not None
    patient = db_session.get(Patient, patient_user.patient_id)
    assert patient is not None and patient.full_name == "Yasmine Bouzid"


def test_seed_never_overwrites_existing_demo_password(
    client: TestClient, db_session: Session
) -> None:
    seed.seed_database(db_session)
    account = next(
        a for a in seed.DEMO_ACCOUNTS if a.email == "secretariat@medqueue.dz"
    )
    user = user_repository.get_by_email_lower(db_session, account.email)
    assert user is not None
    custom_hash = hash_password("custompass123")
    user.password_hash = custom_hash
    db_session.flush()

    seed.seed_database(db_session)
    db_session.refresh(user)
    assert user.password_hash == custom_hash

    ok = client.post(
        "/auth/login", json={"email": account.email, "password": "custompass123"}
    )
    denied = client.post(
        "/auth/login", json={"email": account.email, "password": account.password}
    )
    assert ok.status_code == 200
    assert denied.status_code == 401
    assert denied.json() == {"detail": "UNAUTHORIZED"}
