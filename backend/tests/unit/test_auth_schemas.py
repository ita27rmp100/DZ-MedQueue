"""Unit tests for authentication schemas (no database required)."""

import uuid

import pytest
from pydantic import ValidationError

from app.core.security import BCRYPT_MAX_PASSWORD_BYTES
from app.models import User
from app.schemas.auth import (
    MIN_PASSWORD_LENGTH,
    AuthResponse,
    LoginRequest,
    MeResponse,
    RegisterRequest,
    UserPublic,
)


def test_register_request_normalizes_email_and_strips_text() -> None:
    payload = RegisterRequest.model_validate(
        {
            "fullName": "  Amina Benali  ",
            "email": "  Patient@MedQueue.DZ  ",
            "password": "patient123",
            "phone": "  +213550000000  ",
        }
    )
    assert payload.full_name == "Amina Benali"
    assert payload.email == "patient@medqueue.dz"
    assert payload.password == "patient123"
    assert payload.phone == "+213550000000"
    assert payload.model_dump(by_alias=True)["fullName"] == "Amina Benali"
    assert "full_name" not in payload.model_dump(by_alias=True)


def test_register_request_defaults_phone_to_empty_string() -> None:
    payload = RegisterRequest(
        full_name="Karim", email="karim@medqueue.dz", password="secret6"
    )
    assert payload.phone == ""


def test_login_request_normalizes_email() -> None:
    payload = LoginRequest.model_validate(
        {"email": "  Patient@MedQueue.DZ ", "password": "secret"}
    )
    assert payload.email == "patient@medqueue.dz"
    assert payload.password == "secret"


@pytest.mark.parametrize("email", ["patient@medqueue.test", "user@example.test"])
def test_special_use_test_tld_is_rejected(email: str) -> None:
    with pytest.raises(ValidationError):
        RegisterRequest(full_name="Amina", email=email, password="patient123")
    with pytest.raises(ValidationError):
        LoginRequest(email=email, password="secret")


@pytest.mark.parametrize(
    "payload",
    [
        {"email": "patient@medqueue.dz", "password": "secret123"},
        {"fullName": "A", "email": "patient@medqueue.dz", "password": "secret123"},
        {"fullName": "Amina", "email": "not-an-email", "password": "secret123"},
        {"fullName": "Amina", "email": "patient@medqueue.dz", "password": "12345"},
        {
            "fullName": "Amina",
            "email": "patient@medqueue.dz",
            "password": "a" * (BCRYPT_MAX_PASSWORD_BYTES + 1),
        },
        {
            "fullName": "Amina",
            "email": "patient@medqueue.dz",
            "password": "secret123",
            "phone": "x" * 33,
        },
    ],
)
def test_register_request_rejects_invalid_payloads(payload: dict) -> None:
    with pytest.raises(ValidationError):
        RegisterRequest.model_validate(payload)


def test_password_minimum_matches_frontend() -> None:
    assert MIN_PASSWORD_LENGTH == 6
    payload = RegisterRequest(
        full_name="Amina", email="amina@medqueue.dz", password="123456"
    )
    assert payload.password == "123456"


def test_multibyte_password_limit_is_measured_in_bytes() -> None:
    # 25 characters x 3 bytes = 75 bytes > 72, even though >= 6 characters.
    with pytest.raises(ValidationError):
        RegisterRequest(
            full_name="Amina",
            email="amina@medqueue.dz",
            password="€" * 25,
        )


def test_user_public_serializes_camel_case_and_never_exposes_password_hash() -> None:
    user = User(
        id=uuid.uuid4(),
        full_name="Amina Benali",
        email="amina@medqueue.dz",
        password_hash="must-never-leak",
        role="PATIENT",
    )
    data = UserPublic.model_validate(user).model_dump(by_alias=True)
    assert set(data) == {
        "id",
        "fullName",
        "email",
        "role",
        "patientId",
        "doctorId",
    }
    assert data["fullName"] == "Amina Benali"
    assert data["email"] == "amina@medqueue.dz"
    assert data["role"] == "PATIENT"
    assert data["patientId"] is None
    assert data["doctorId"] is None
    assert "must-never-leak" not in str(data)
    assert "passwordHash" not in data


def test_auth_response_keeps_token_fields_snake_case_and_user_camel_case() -> None:
    user = User(
        id=uuid.uuid4(),
        full_name="Amina Benali",
        email="amina@medqueue.dz",
        password_hash="must-never-leak",
        role="PATIENT",
    )
    response = AuthResponse(
        access_token="signed.jwt.value",
        user=UserPublic.model_validate(user),
    )
    data = response.model_dump(by_alias=True)
    assert data["access_token"] == "signed.jwt.value"
    assert data["token_type"] == "bearer"
    assert data["user"]["fullName"] == "Amina Benali"
    assert "must-never-leak" not in str(data)


def test_me_response_exposes_only_user() -> None:
    user = User(
        id=uuid.uuid4(),
        full_name="Dr Test",
        email="docteur@medqueue.dz",
        password_hash="must-never-leak",
        role="DOCTOR",
    )
    data = MeResponse(user=UserPublic.model_validate(user)).model_dump(by_alias=True)
    assert set(data) == {"user"}
    assert data["user"]["role"] == "DOCTOR"
    assert "must-never-leak" not in str(data)


def test_user_public_uses_uuid_identifiers() -> None:
    user_id = uuid.uuid4()
    patient_id = uuid.uuid4()
    data = UserPublic(
        id=user_id,
        full_name="Amina",
        email="amina@medqueue.dz",
        role="PATIENT",
        patient_id=patient_id,
    ).model_dump(by_alias=True)
    assert data["id"] == user_id
    assert data["patientId"] == patient_id
