"""Unit tests for engine/session wiring and the DB check script (no database)."""

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from app.core import database
from app.core.config import get_settings
from app.main import create_app
from scripts import check_db


class SpySession:
    def __init__(self) -> None:
        self.closed = False

    def close(self) -> None:
        self.closed = True


def test_build_engine_configures_psycopg3_and_short_timeouts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    real_create_engine = database.create_engine
    captured: dict[str, object] = {}

    def spy(dsn: str, **kwargs: object) -> Engine:
        captured.update(kwargs)
        return real_create_engine(dsn, **kwargs)

    monkeypatch.setattr(database, "create_engine", spy)
    engine = database.build_engine(get_settings().database_url)
    assert isinstance(engine, Engine)
    assert engine.dialect.name == "postgresql"
    assert engine.dialect.driver == "psycopg"
    assert captured["pool_pre_ping"] is True
    assert captured["connect_args"] == {"connect_timeout": 5}
    assert engine.pool.checkedout() == 0
    engine.dispose()


def test_session_factory_does_not_open_a_connection() -> None:
    factory = database.create_session_factory(
        database.build_engine(get_settings().database_url)
    )
    assert isinstance(factory, sessionmaker)
    session = factory()
    assert isinstance(session, Session)
    assert session.autoflush is False
    assert session.expire_on_commit is False
    session.close()


def _spy_session_factory(sessions: list[SpySession]) -> object:
    def factory() -> SpySession:
        session = SpySession()
        sessions.append(session)
        return session

    return factory


def test_get_db_closes_session_on_normal_exit(monkeypatch: pytest.MonkeyPatch) -> None:
    sessions: list[SpySession] = []
    monkeypatch.setattr(
        database, "get_session_factory", lambda: _spy_session_factory(sessions)
    )

    generator = database.get_db()
    session = next(generator)
    assert session is sessions[0]
    assert session.closed is False
    with pytest.raises(StopIteration):
        next(generator)
    assert session.closed is True


def test_get_db_closes_session_on_exception(monkeypatch: pytest.MonkeyPatch) -> None:
    sessions: list[SpySession] = []
    monkeypatch.setattr(
        database, "get_session_factory", lambda: _spy_session_factory(sessions)
    )

    generator = database.get_db()
    session = next(generator)
    with pytest.raises(RuntimeError):
        generator.throw(RuntimeError("request failed"))
    assert session.closed is True


def test_health_does_not_use_the_database(monkeypatch: pytest.MonkeyPatch) -> None:
    def forbidden(*args: object, **kwargs: object) -> None:
        raise AssertionError("/health must not access the database")

    monkeypatch.setattr(database, "get_engine", forbidden)
    monkeypatch.setattr(database, "get_session_factory", forbidden)
    response = TestClient(create_app()).get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_check_target_never_prints_raw_error(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    secret = "FAKE_SECRET_VALUE_MUST_NOT_LEAK"
    dsn = f"postgresql+psycopg://u:{secret}@db.example:5432/postgres"

    class FailingConnection:
        def __enter__(self) -> None:
            raise OperationalError("SELECT 1", {}, ValueError(f"password={secret}"))

        def __exit__(self, *args: object) -> bool:
            return False

    class FailingEngine:
        def connect(self) -> FailingConnection:
            return FailingConnection()

    monkeypatch.setattr(
        check_db.database, "get_engine_for_dsn", lambda _: FailingEngine()
    )
    assert check_db.check_target("DEV", dsn) is False
    output = capsys.readouterr().out
    assert output == "DEV: ERREUR OperationalError\n"
    assert secret not in output
    assert dsn not in output


def test_check_script_does_not_fall_back_to_dev_when_test_dsn_is_unset(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    dsn = "postgresql+psycopg://u:p@localhost:5432/medqueue_dev"
    monkeypatch.setattr(
        check_db,
        "get_settings",
        lambda: SimpleNamespace(database_url=dsn, test_database_url=None),
    )
    monkeypatch.setattr(check_db.database, "dispose_engines", lambda: None)
    monkeypatch.setattr(check_db, "check_target", lambda label, target: True)

    assert check_db.main() == 0
    assert capsys.readouterr().out == "TEST: NON_DEFINIE\n"
