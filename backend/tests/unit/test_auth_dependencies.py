"""Unit tests for get_current_user and require_role without a database."""

from __future__ import annotations

import uuid

import pytest
from fastapi.security import HTTPAuthorizationCredentials

from app.api.dependencies import (
    bearer_scheme,
    get_current_user,
    get_db,
    require_role,
)
from app.core.database import get_db as core_get_db
from app.core.errors import AppError
from app.core.security import create_access_token
from app.models import User
from tests.unit.fakes import RecordingSession


def _user(role: str = "PATIENT") -> User:
    return User(
        id=uuid.uuid4(),
        full_name="Amina Benali",
        email="patient@medqueue.dz",
        password_hash="hashed",
        role=role,
    )


def _bearer(token: str) -> HTTPAuthorizationCredentials:
    return HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)


def test_get_db_is_reexported() -> None:
    assert get_db is core_get_db
    assert bearer_scheme.auto_error is False


def test_get_current_user_requires_credentials() -> None:
    with pytest.raises(AppError) as exc_info:
        get_current_user(credentials=None, session=RecordingSession())  # type: ignore[arg-type]
    assert (exc_info.value.status_code, exc_info.value.detail) == (
        401,
        "UNAUTHORIZED",
    )


def test_get_current_user_rejects_non_bearer_scheme() -> None:
    credentials = HTTPAuthorizationCredentials(scheme="Basic", credentials="abc")
    with pytest.raises(AppError) as exc_info:
        get_current_user(credentials=credentials, session=RecordingSession())  # type: ignore[arg-type]
    assert exc_info.value.status_code == 401


def test_get_current_user_rejects_invalid_token() -> None:
    with pytest.raises(AppError) as exc_info:
        get_current_user(
            credentials=_bearer("not.a.jwt"), session=RecordingSession()  # type: ignore[arg-type]
        )
    assert exc_info.value.status_code == 401


def test_get_current_user_rejects_expired_token() -> None:
    token = create_access_token(uuid.uuid4(), "PATIENT", expires_minutes=-1)
    with pytest.raises(AppError) as exc_info:
        get_current_user(
            credentials=_bearer(token), session=RecordingSession()  # type: ignore[arg-type]
        )
    assert exc_info.value.status_code == 401


def test_get_current_user_rejects_deleted_user(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "app.api.dependencies.user_repository.get_by_id", lambda _s, _id: None
    )
    token = create_access_token(uuid.uuid4(), "PATIENT")
    with pytest.raises(AppError) as exc_info:
        get_current_user(
            credentials=_bearer(token), session=RecordingSession()  # type: ignore[arg-type]
        )
    assert exc_info.value.status_code == 401


def test_get_current_user_rejects_stale_role_from_token(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user = _user(role="PATIENT")
    monkeypatch.setattr(
        "app.api.dependencies.user_repository.get_by_id", lambda _s, _id: user
    )
    token = create_access_token(user.id, "SECRETARY")
    with pytest.raises(AppError) as exc_info:
        get_current_user(
            credentials=_bearer(token), session=RecordingSession()  # type: ignore[arg-type]
        )
    assert exc_info.value.status_code == 401


def test_get_current_user_returns_database_user(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user = _user(role="SECRETARY")
    monkeypatch.setattr(
        "app.api.dependencies.user_repository.get_by_id", lambda _s, _id: user
    )
    token = create_access_token(user.id, "SECRETARY")

    result = get_current_user(
        credentials=_bearer(token), session=RecordingSession()  # type: ignore[arg-type]
    )
    assert result is user
    assert result.role == "SECRETARY"


def test_require_role_allows_matching_database_role() -> None:
    user = _user(role="SECRETARY")
    assert require_role("SECRETARY", "DOCTOR")(user=user) is user


def test_require_role_forbids_insufficient_database_role() -> None:
    user = _user(role="PATIENT")
    with pytest.raises(AppError) as exc_info:
        require_role("SECRETARY", "DOCTOR")(user=user)
    assert (exc_info.value.status_code, exc_info.value.detail) == (
        403,
        "FORBIDDEN",
    )
