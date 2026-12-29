"""Shared pytest setup.

Unit tests must never touch a real database: before any test module imports the
application, this conftest captures the real database URLs (environment first,
then backend/.env) WITHOUT ever displaying them, then replaces them with fake
URLs and an ephemeral JWT secret. Integration tests read the captured real test
URL from pytest config and skip/fail explicitly when it is missing or unsafe.
"""

from __future__ import annotations

import os
import secrets
from pathlib import Path

from app.core.config import get_settings
from app.core.database import dispose_engines

# Fake URLs are never connected to; no secret is hardcoded in the codebase.
DEV_DSN = "postgresql+psycopg://test:test@localhost:5432/medqueue_dev"
TEST_DSN = "postgresql+psycopg://test:test@localhost:5432/medqueue_test"
ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


def _parse_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if key.startswith("export "):
            key = key[len("export ") :].strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
            value = value[1:-1]
        values[key] = value
    return values


def _capture_real_url(name: str, env_file_values: dict[str, str]) -> str | None:
    value = os.environ.get(name)
    if value and value.strip():
        return value
    value = env_file_values.get(name)
    if value and value.strip():
        return value
    return None


_env_file_values = _parse_env_file(ENV_FILE)
REAL_DATABASE_URL = _capture_real_url("DATABASE_URL", _env_file_values)
REAL_TEST_DATABASE_URL = _capture_real_url("TEST_DATABASE_URL", _env_file_values)


def pytest_configure(config: object) -> None:
    # Stored on config (never printed) so integration fixtures can read them.
    config.real_database_url = REAL_DATABASE_URL  # type: ignore[attr-defined]
    config.real_test_database_url = REAL_TEST_DATABASE_URL  # type: ignore[attr-defined]


# Installed before test modules import app.main -> get_settings().
os.environ["JWT_SECRET"] = secrets.token_urlsafe(32)
os.environ["DATABASE_URL"] = DEV_DSN
os.environ["TEST_DATABASE_URL"] = TEST_DSN

get_settings.cache_clear()
dispose_engines()
