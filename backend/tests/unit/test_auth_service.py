"""Unit tests for the auth service without a database."""

from __future__ import annotations

import types
import uuid

import pytest
from sqlalchemy.exc import IntegrityError

from app.core.errors import AppError
from app.core.security import decode_access_token, hash_password, verify_password
from app.models import Patient, User
from app.schemas.auth import LoginRequest, RegisterRequest
from app.services import auth_service
from tests.unit.fakes import RecordingSession


def _register_payload(**overrides: object) -> RegisterRequest:
    data: dict[str, object] = {
        "fullName": "Amina Benali",
        "email": "  Patient@MedQueue.DZ ",
        "password": "patient123",
        "phone": "+213550000000",
    }
    data.update(overrides)
    return RegisterRequest.model_validate(data)


def _existing_user(password: str = "patient123", role: str = "PATIENT") -> User:
    return User(
        full_name="Amina Benali",
        email="patient@medqueue.dz",
        password_hash=hash_password(password),
        role=role,
    )


def _integrity_error(constraint: str) -> IntegrityError:
    orig = types.SimpleNamespace(diag=types.SimpleNamespace(constraint_name=constraint))
    return IntegrityError("INSERT ...", {}, orig)


def test_register_creates_patient_and_patient_user_in_one_commit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        auth_service.user_repository, "get_by_email_lower", lambda _s, _e: None
    )
    session = RecordingSession()

    response = auth_service.register(_register_payload(), session)  # type: ignore[arg-type]

    assert session.commits == 1
    assert session.rollbacks == 0
    assert len(session.added) == 2
    patient, user = session.added
    assert isinstance(patient, Patient)
    assert isinstance(user, User)
    assert patient.full_name == "Amina Benali"
    assert patient.phone == "+213550000000"
    assert user.role == "PATIENT"
    assert user.email == "patient@medqueue.dz"
    assert user.patient is patient
    assert user.patient_id == patient.id
    assert user.password_hash != "patient123"
    assert verify_password("patient123", user.password_hash) is True

    data = response.model_dump(by_alias=True)
    assert data["token_type"] == "bearer"
    assert data["user"]["fullName"] == "Amina Benali"
    assert data["user"]["patientId"] == patient.id
    assert data["user"]["doctorId"] is None
    assert "password_hash" not in data
    assert "passwordHash" not in str(data)
    claims = decode_access_token(data["access_token"])
    assert claims.sub == user.id
    assert claims.role == "PATIENT"


def test_register_rejects_existing_email_without_hashing_or_writing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        auth_service.user_repository,
        "get_by_email_lower",
        lambda _s, _e: _existing_user(),
    )
    monkeypatch.setattr(
        auth_service,
        "hash_password",
        lambda _p: pytest.fail("hash_password should not run for a duplicate email"),
    )
    session = RecordingSession()

    with pytest.raises(AppError) as exc_info:
        auth_service.register(_register_payload(), session)  # type: ignore[arg-type]

    assert exc_info.value.status_code == 409
    assert exc_info.value.detail == "EMAIL_ALREADY_EXISTS"
    assert session.added == []
    assert session.commits == 0
    assert session.rollbacks == 0


def test_register_maps_unique_email_race_to_409_and_rolls_back(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        auth_service.user_repository, "get_by_email_lower", lambda _s, _e: None
    )
    session = RecordingSession(commit_error=_integrity_error("uq_users_email_lower"))

    with pytest.raises(AppError) as exc_info:
        auth_service.register(_register_payload(), session)  # type: ignore[arg-type]

    assert exc_info.value.status_code == 409
    assert exc_info.value.detail == "EMAIL_ALREADY_EXISTS"
    assert session.rollbacks == 1


def test_register_maps_email_race_by_orig_message_when_no_diag(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        auth_service.user_repository, "get_by_email_lower", lambda _s, _e: None
    )
    orig = Exception(
        'duplicate key value violates unique constraint "uq_users_email_lower"'
    )
    session = RecordingSession(commit_error=IntegrityError("INSERT ...", {}, orig))

    with pytest.raises(AppError) as exc_info:
        auth_service.register(_register_payload(), session)  # type: ignore[arg-type]

    assert exc_info.value.status_code == 409
    assert session.rollbacks == 1


@pytest.mark.parametrize(
    "constraint",
    ["uq_user_patient", "ck_users_role_fk_consistent", "patients_pkey"],
)
def test_register_does_not_map_other_integrity_errors_to_409(
    monkeypatch: pytest.MonkeyPatch, constraint: str
) -> None:
    monkeypatch.setattr(
        auth_service.user_repository, "get_by_email_lower", lambda _s, _e: None
    )
    session = RecordingSession(commit_error=_integrity_error(constraint))

    with pytest.raises(IntegrityError) as exc_info:
        auth_service.register(_register_payload(), session)  # type: ignore[arg-type]

    assert exc_info.value.orig.diag.constraint_name == constraint  # type: ignore[attr-defined]
    assert session.rollbacks == 1


def test_register_rolls_back_on_unexpected_commit_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        auth_service.user_repository, "get_by_email_lower", lambda _s, _e: None
    )
    session = RecordingSession(commit_error=RuntimeError("boom"))

    with pytest.raises(RuntimeError):
        auth_service.register(_register_payload(), session)  # type: ignore[arg-type]

    assert session.rollbacks == 1


def test_register_does_not_touch_session_when_password_is_too_long(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        auth_service.user_repository, "get_by_email_lower", lambda _s, _e: None
    )
    session = RecordingSession()

    with pytest.raises(ValueError):
        auth_service.register(
            _register_payload(password="a" * 73), session  # type: ignore[arg-type]
        )

    assert session.added == []
    assert session.commits == 0
    assert session.rollbacks == 0


def test_authenticate_valid_credentials_returns_token_and_public_user(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user = _existing_user()
    user.id = uuid.uuid4()
    user.patient_id = uuid.uuid4()
    monkeypatch.setattr(
        auth_service.user_repository, "get_by_email_lower", lambda _s, _e: user
    )
    session = RecordingSession()

    response = auth_service.authenticate(
        LoginRequest.model_validate(
            {"email": "  Patient@MedQueue.DZ ", "password": "patient123"}
        ),
        session,  # type: ignore[arg-type]
    )

    data = response.model_dump(by_alias=True)
    assert decode_access_token(data["access_token"]).role == "PATIENT"
    assert data["user"]["email"] == "patient@medqueue.dz"
    assert "password_hash" not in data
    assert "passwordHash" not in str(data)


def test_authenticate_unknown_email_uses_dummy_hash_and_returns_401(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        auth_service.user_repository, "get_by_email_lower", lambda _s, _e: None
    )
    called: list[str] = []
    monkeypatch.setattr(
        auth_service,
        "verify_dummy_password",
        lambda password: called.append(password) or False,
    )
    monkeypatch.setattr(
        auth_service,
        "verify_password",
        lambda _p, _h: pytest.fail("verify_password should not run without a user"),
    )

    with pytest.raises(AppError) as exc_info:
        auth_service.authenticate(
            LoginRequest(email="unknown@medqueue.dz", password="wrongpass"),
            RecordingSession(),  # type: ignore[arg-type]
        )

    assert (exc_info.value.status_code, exc_info.value.detail) == (
        401,
        "UNAUTHORIZED",
    )
    assert called == ["wrongpass"]


def test_authenticate_wrong_password_returns_identical_401(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user = _existing_user()
    monkeypatch.setattr(
        auth_service.user_repository, "get_by_email_lower", lambda _s, _e: user
    )
    monkeypatch.setattr(
        auth_service,
        "verify_dummy_password",
        lambda _p: pytest.fail("dummy hash should only run for unknown emails"),
    )

    with pytest.raises(AppError) as exc_info:
        auth_service.authenticate(
            LoginRequest(email="patient@medqueue.dz", password="wrongpass"),
            RecordingSession(),  # type: ignore[arg-type]
        )

    assert (exc_info.value.status_code, exc_info.value.detail) == (
        401,
        "UNAUTHORIZED",
    )
