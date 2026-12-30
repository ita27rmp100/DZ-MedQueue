"""Integration tests for /auth/* on the real test database, all data rolled back."""

from __future__ import annotations

import uuid
from typing import Annotated

import pytest
from fastapi import Depends
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import require_role
from app.core.security import create_access_token, decode_access_token, verify_password
from app.models import Patient, User

pytestmark = pytest.mark.usefixtures("real_test_database_url")

SecretaryOnly = Annotated[User, Depends(require_role("SECRETARY"))]


def _uid() -> str:
    return uuid.uuid4().hex[:10]


def _email() -> str:
    return f"patient.{_uid()}@medqueue.dz"


def _register_body(*, email: str, password: str = "patient123") -> dict[str, str]:
    return {
        "fullName": "  Amina Benali  ",
        "email": email,
        "password": password,
        "phone": "+213550000000",
    }


def _assert_public_user_shape(user: dict) -> None:
    assert set(user) == {
        "id",
        "fullName",
        "email",
        "role",
        "patientId",
        "doctorId",
    }
    assert uuid.UUID(user["id"])
    assert uuid.UUID(user["patientId"])
    assert user["doctorId"] is None
    assert user["fullName"] == "Amina Benali"
    assert user["role"] == "PATIENT"


def test_register_creates_patient_and_user_in_one_transaction(
    client: TestClient, db_session: Session
) -> None:
    email = _email()
    response = client.post(
        "/auth/register", json=_register_body(email=f"  {email.upper()}  ")
    )

    assert response.status_code == 201
    body = response.json()
    assert set(body) == {"access_token", "token_type", "user"}
    assert body["token_type"] == "bearer"
    assert "password_hash" not in str(body)
    assert "passwordHash" not in str(body)
    assert body["user"]["email"] == email
    _assert_public_user_shape(body["user"])

    claims = decode_access_token(body["access_token"])
    assert str(claims.sub) == body["user"]["id"]
    assert claims.role == "PATIENT"

    user = db_session.scalar(select(User).where(User.email == email))
    assert user is not None
    assert user.role == "PATIENT"
    assert user.patient_id == uuid.UUID(body["user"]["patientId"])
    assert verify_password("patient123", user.password_hash) is True
    patient = db_session.get(Patient, user.patient_id)
    assert patient is not None
    assert patient.full_name == "Amina Benali"
    assert patient.phone == "+213550000000"


def test_register_duplicate_email_in_uppercase_returns_409(
    client: TestClient, db_session: Session
) -> None:
    email = _email()
    first = client.post("/auth/register", json=_register_body(email=email))
    assert first.status_code == 201

    duplicate = client.post("/auth/register", json=_register_body(email=email.upper()))
    assert duplicate.status_code == 409
    assert duplicate.json() == {"detail": "EMAIL_ALREADY_EXISTS"}

    users = db_session.scalars(select(User).where(User.email == email)).all()
    assert len(users) == 1
    assert users[0].patient_id is not None


def test_login_valid_credentials_returns_user_and_token(client: TestClient) -> None:
    email = _email()
    registered = client.post("/auth/register", json=_register_body(email=email))
    assert registered.status_code == 201

    response = client.post(
        "/auth/login",
        json={"email": f"  {email.upper()} ", "password": "patient123"},
    )
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"access_token", "token_type", "user"}
    assert body["token_type"] == "bearer"
    assert body["user"] == registered.json()["user"]
    assert body["user"]["email"] == email
    _assert_public_user_shape(body["user"])
    assert "password_hash" not in str(body)
    assert "passwordHash" not in str(body)
    assert str(decode_access_token(body["access_token"]).sub) == body["user"]["id"]


def test_login_unknown_email_and_wrong_password_return_identical_401(
    client: TestClient,
) -> None:
    email = _email()
    assert (
        client.post("/auth/register", json=_register_body(email=email)).status_code
        == 201
    )

    bad_password = client.post(
        "/auth/login", json={"email": email, "password": "wrongpass"}
    )
    unknown_email = client.post(
        "/auth/login", json={"email": _email(), "password": "wrongpass"}
    )

    assert bad_password.status_code == 401
    assert unknown_email.status_code == 401
    assert bad_password.json() == unknown_email.json() == {"detail": "UNAUTHORIZED"}


@pytest.mark.parametrize(
    "payload",
    [
        {"fullName": "A", "email": "patient@medqueue.dz", "password": "patient123"},
        {"fullName": "Amina", "email": "bad-email", "password": "patient123"},
        {
            "fullName": "Amina",
            "email": "patient@medqueue.test",
            "password": "patient123",
        },
        {"fullName": "Amina", "email": "patient@medqueue.dz", "password": "12345"},
    ],
)
def test_register_invalid_payload_returns_422(
    client: TestClient, payload: dict[str, str]
) -> None:
    response = client.post("/auth/register", json=payload)
    assert response.status_code == 422


@pytest.mark.parametrize(
    "payload",
    [
        {"email": "bad-email", "password": "patient123"},
        {"email": "patient@medqueue.dz"},
    ],
)
def test_login_invalid_payload_returns_422(
    client: TestClient, payload: dict[str, str]
) -> None:
    response = client.post("/auth/login", json=payload)
    assert response.status_code == 422


def test_me_with_valid_token_returns_user(client: TestClient) -> None:
    email = _email()
    registered = client.post("/auth/register", json=_register_body(email=email))
    assert registered.status_code == 201
    token = registered.json()["access_token"]

    response = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"user"}
    assert body["user"] == registered.json()["user"]
    assert "password_hash" not in str(body)
    assert "passwordHash" not in str(body)


def test_me_without_token_returns_401(client: TestClient) -> None:
    response = client.get("/auth/me")
    assert response.status_code == 401
    assert response.json() == {"detail": "UNAUTHORIZED"}


def test_me_with_expired_token_returns_401(client: TestClient) -> None:
    email = _email()
    registered = client.post("/auth/register", json=_register_body(email=email))
    assert registered.status_code == 201
    user_id = uuid.UUID(registered.json()["user"]["id"])
    expired = create_access_token(user_id, "PATIENT", expires_minutes=-1)

    response = client.get("/auth/me", headers={"Authorization": f"Bearer {expired}"})
    assert response.status_code == 401
    assert response.json() == {"detail": "UNAUTHORIZED"}


def test_require_role_returns_403_for_patient_account(
    client: TestClient, db_session: Session
) -> None:
    email = _email()
    registered = client.post("/auth/register", json=_register_body(email=email))
    assert registered.status_code == 201
    token = registered.json()["access_token"]

    def secretary_only(user: SecretaryOnly) -> dict[str, str]:
        return {"role": user.role}

    client.app.add_api_route("/_test/secretary-only", secretary_only, methods=["GET"])

    forbidden = client.get(
        "/_test/secretary-only", headers={"Authorization": f"Bearer {token}"}
    )
    assert forbidden.status_code == 403
    assert forbidden.json() == {"detail": "FORBIDDEN"}

    # A SECRETARY account in the database passes the same dependency.
    user = db_session.scalar(select(User).where(User.email == email))
    assert user is not None
    user.role = "SECRETARY"
    user.patient_id = None
    db_session.flush()
    secretary_token = create_access_token(user.id, "SECRETARY")

    allowed = client.get(
        "/_test/secretary-only",
        headers={"Authorization": f"Bearer {secretary_token}"},
    )
    assert allowed.status_code == 200
    assert allowed.json() == {"role": "SECRETARY"}
