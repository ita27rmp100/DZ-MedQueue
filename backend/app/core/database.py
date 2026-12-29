"""SQLAlchemy 2 engine, session factory and FastAPI database dependency."""

from collections.abc import Iterator

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

CONNECT_TIMEOUT_SECONDS = 5
POOL_SIZE = 5
MAX_OVERFLOW = 10
POOL_TIMEOUT_SECONDS = 10
POOL_RECYCLE_SECONDS = 1800

_engines: dict[str, Engine] = {}
_session_factories: dict[str, sessionmaker[Session]] = {}


def build_engine(dsn: str) -> Engine:
    """Create a lazy engine for *dsn*: no network connection is opened here."""
    return create_engine(
        dsn,
        pool_pre_ping=True,
        pool_size=POOL_SIZE,
        max_overflow=MAX_OVERFLOW,
        pool_timeout=POOL_TIMEOUT_SECONDS,
        pool_recycle=POOL_RECYCLE_SECONDS,
        connect_args={"connect_timeout": CONNECT_TIMEOUT_SECONDS},
    )


def get_engine_for_dsn(dsn: str) -> Engine:
    """Return the process-wide cached engine for *dsn*."""
    if dsn not in _engines:
        _engines[dsn] = build_engine(dsn)
    return _engines[dsn]


def get_engine() -> Engine:
    """Return the cached engine for the development database."""
    return get_engine_for_dsn(get_settings().database_url)


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Build a session factory bound to *engine* (no implicit flush/commit)."""
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_session_factory_for_dsn(dsn: str) -> sessionmaker[Session]:
    """Return the cached session factory for *dsn*."""
    if dsn not in _session_factories:
        _session_factories[dsn] = create_session_factory(get_engine_for_dsn(dsn))
    return _session_factories[dsn]


def get_session_factory() -> sessionmaker[Session]:
    """Return the cached session factory for the development database."""
    return get_session_factory_for_dsn(get_settings().database_url)


def get_db() -> Iterator[Session]:
    """FastAPI dependency: yield one session per request and always close it."""
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()


def dispose_engines() -> None:
    """Dispose cached connection pools (verification script and tests)."""
    for engine in _engines.values():
        engine.dispose()
    _engines.clear()
    _session_factories.clear()
