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


def test_postgresql_urls_are_normalized_to_psycopg3(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(
        "DATABASE_URL", "postgresql://dev:dev@localhost:5432/medqueue_dev"
    )
    monkeypatch.setenv(
        "TEST_DATABASE_URL", "postgresql://test:test@localhost:5432/medqueue_test"
    )
    settings = Settings(_env_file=None)
    assert settings.database_url.startswith("postgresql+psycopg://")
    assert settings.test_database_url is not None
    assert settings.test_database_url.startswith("postgresql+psycopg://")


@pytest.mark.parametrize(
    "bad_url",
    [
        "sqlite:///medqueue.db",
        "postgresql+psycopg2://dev:dev@localhost:5432/medqueue_dev",
        "mysql://dev:dev@localhost:5432/medqueue_dev",
    ],
)
def test_non_psycopg3_url_is_rejected(
    monkeypatch: pytest.MonkeyPatch, bad_url: str
) -> None:
    monkeypatch.setenv("DATABASE_URL", bad_url)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_missing_database_url_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(ValidationError) as exc_info:
        Settings(_env_file=None)
    assert exc_info.value.errors()[0]["loc"][0] == "database_url"


def test_missing_test_database_url_is_optional(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("TEST_DATABASE_URL", raising=False)
    assert Settings(_env_file=None).test_database_url is None


def test_blank_test_database_url_is_treated_as_unset(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TEST_DATABASE_URL", "   ")
    assert Settings(_env_file=None).test_database_url is None


def test_identical_test_database_url_is_rejected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@dev-host:5432/postgres")
    monkeypatch.setenv("TEST_DATABASE_URL", "postgresql://u:p@dev-host:5432/postgres")
    with pytest.raises(ValidationError) as exc_info:
        Settings(_env_file=None)
    assert exc_info.value.errors()[0]["loc"][0] == "test_database_url"


def test_same_host_and_database_name_with_other_credentials_is_rejected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://dev:dev@dev-host:5432/postgres")
    monkeypatch.setenv(
        "TEST_DATABASE_URL", "postgresql://test:test@dev-host:5432/postgres"
    )
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_two_hosts_with_same_database_name_are_accepted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@dev-host:5432/postgres")
    monkeypatch.setenv("TEST_DATABASE_URL", "postgresql://u:p@test-host:5432/postgres")
    settings = Settings(_env_file=None)
    assert settings.database_url == "postgresql+psycopg://u:p@dev-host:5432/postgres"
