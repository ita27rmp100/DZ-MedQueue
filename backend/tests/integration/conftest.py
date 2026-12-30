"""Integration fixtures: real TEST database only, never the dev database.

The real URLs are captured by tests/conftest.py before it installs fake unit-test
values. This module never prints URLs and never falls back to DATABASE_URL.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.api.dependencies import get_db
from app.core.config import Settings, _database_identity
from app.core.database import build_engine, create_session_factory
from app.main import create_app


def _normalize_dsn(value: str) -> str:
    normalized = Settings.normalize_postgres_dsn(value)
    assert normalized is not None
    return normalized


@pytest.fixture(scope="session")
def real_test_database_url(request: pytest.FixtureRequest) -> str:
    real_test = getattr(request.config, "real_test_database_url", None)
    if not real_test:
        pytest.skip(
            "TEST_DATABASE_URL n'est pas configurée ; tests d'intégration ignorés "
            "(base de test explicite requise)."
        )

    test_url = _normalize_dsn(real_test)

    real_dev = getattr(request.config, "real_database_url", None)
    if real_dev:
        dev_url = _normalize_dsn(real_dev)
        same_url = test_url == dev_url
        same_identity = _database_identity(test_url) == _database_identity(dev_url)
        same_rendered = make_url(test_url) == make_url(dev_url)
        if same_url or same_identity or same_rendered:
            pytest.fail(
                "TEST_DATABASE_URL désigne la même base que DATABASE_URL ; "
                "exécution refusée."
            )

    return test_url


@pytest.fixture(scope="session")
def engine(real_test_database_url: str):
    db_engine = build_engine(real_test_database_url)
    try:
        yield db_engine
    finally:
        db_engine.dispose()


@pytest.fixture
def db_session(engine) -> Iterator[Session]:
    connection = engine.connect()
    transaction = connection.begin()
    session = create_session_factory(engine)(
        bind=connection, join_transaction_mode="create_savepoint"
    )
    try:
        yield session
    finally:
        session.close()
        if transaction.is_active:
            transaction.rollback()
        connection.close()


@pytest.fixture
def client(db_session: Session) -> Iterator[TestClient]:
    """HTTP client wired to the rollback-only db_session (never to dev DB)."""
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db_session
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
