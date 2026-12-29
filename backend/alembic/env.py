"""Alembic environment: URL comes from Settings, never from alembic.ini."""

from __future__ import annotations

from logging.config import fileConfig

from sqlalchemy.engine import Connection

from alembic import context

# Importing app.models ensures every mapped class is registered on Base.metadata.
from app import models  # noqa: F401
from app.core.config import get_settings
from app.core.database import build_engine
from app.models.base import Base

config = context.config

if config.config_file_name is not None and config.attributes.get(
    "configure_logger", True
):
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def resolve_database_url() -> str:
    """Select the database URL explicitly (no fallback to the dev database)."""
    settings = get_settings()
    target = context.get_x_argument(as_dictionary=True).get("db")
    if target == "test":
        test_url = settings.test_database_url
        if test_url is None:
            raise RuntimeError(
                "TEST_DATABASE_URL is not configured; refusing to fall back to "
                "DATABASE_URL."
            )
        return test_url
    if target not in (None, "dev"):
        raise RuntimeError(
            "Unsupported -x db value. Use 'dev' (default) or 'test' explicitly."
        )
    return settings.database_url


def run_migrations_offline() -> None:
    context.configure(
        url=resolve_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        compare_server_default=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        compare_server_default=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = build_engine(resolve_database_url())
    try:
        with engine.connect() as connection:
            do_run_migrations(connection)
    finally:
        engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
