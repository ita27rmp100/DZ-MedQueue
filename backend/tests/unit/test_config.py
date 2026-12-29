"""Configuration validation tests (no database required)."""

import secrets

import pytest
from pydantic import ValidationError

from app.core.config import Settings, get_settings


@pytest.mark.parametrize(
    "weak_secret",
    [
        "change-me",
        "too-short",
        "x" * 31,
        "change-me-" + "x" * 40,
        "replace-with-a-very-long-random-secret-value",
        "<generer-avec-secrets.token_urlsafe-32>",
        "a" * 64,
    ],
)
def test_weak_jwt_secret_is_rejected(
    monkeypatch: pytest.MonkeyPatch, weak_secret: str
) -> None:
    monkeypatch.setenv("JWT_SECRET", weak_secret)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_missing_jwt_secret_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("JWT_SECRET", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_generated_jwt_secret_is_accepted(monkeypatch: pytest.MonkeyPatch) -> None:
    secret = secrets.token_urlsafe(32)
    monkeypatch.setenv("JWT_SECRET", secret)
    assert Settings(_env_file=None).jwt_secret == secret


def test_session_settings_use_a_strong_secret() -> None:
    secret = get_settings().jwt_secret
    assert len(secret) >= 32
    assert secret != "change-me"
