"""Guardrail: the offline migration SQL must match Base.metadata (no DB)."""

from __future__ import annotations

import io
import re
from pathlib import Path

from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateIndex, CreateTable

from alembic import command
from alembic.config import Config
from app.models import Base

PG = postgresql.dialect()
REVISION = "0001_initial_schema"
EXPECTED_TABLES = [
    "patients",
    "specialties",
    "doctors",
    "users",
    "consultation_days",
    "tickets",
]


def _alembic_config() -> Config:
    root = Path(__file__).resolve().parents[2]
    config = Config(str(root / "alembic.ini"))
    config.set_main_option("script_location", str(root / "alembic"))
    config.attributes["configure_logger"] = False
    return config


def _run_offline_sql(direction: str, revision: str) -> list[str]:
    config = _alembic_config()
    buffer = io.StringIO()
    config.output_buffer = buffer
    if direction == "upgrade":
        command.upgrade(config, revision, sql=True)
    elif direction == "downgrade":
        command.downgrade(config, revision, sql=True)
    else:  # pragma: no cover - defensive
        raise ValueError(direction)

    statements: list[str] = []
    for block in re.split(r";\s*\n", buffer.getvalue()):
        lines = [
            line
            for line in block.splitlines()
            if line.strip() and not line.lstrip().startswith("--")
        ]
        cleaned = "\n".join(lines).strip()
        if cleaned:
            statements.append(cleaned)
    return statements


def _normalize(sql: str) -> str:
    return re.sub(r"\s+", " ", sql).strip()


def _top_level_items(body: str) -> list[str]:
    """Split a CREATE TABLE body on top-level commas (ignoring parens/quotes)."""
    items: list[str] = []
    depth = 0
    quoted = False
    current = ""
    for char in body:
        if char == "'":
            quoted = not quoted
        if not quoted:
            if char == "(":
                depth += 1
            elif char == ")":
                depth -= 1
        if char == "," and depth == 0:
            items.append(_normalize(current))
            current = ""
        else:
            current += char
    items.append(_normalize(current))
    return [item for item in items if item]


def _table_parts(sql: str) -> tuple[str, set[str]]:
    match = re.match(r"CREATE TABLE (\w+) \((.*)\)\s*$", sql.strip(), re.DOTALL)
    assert match is not None, sql[:80]
    return match.group(1), set(_top_level_items(match.group(2)))


def _expected_table_parts(table_name: str) -> set[str]:
    ddl = str(CreateTable(Base.metadata.tables[table_name]).compile(dialect=PG))
    return _table_parts(ddl)[1]


def _expected_index_statements() -> set[str]:
    return {
        _normalize(str(CreateIndex(index).compile(dialect=PG)))
        for table in Base.metadata.tables.values()
        for index in table.indexes
    }


def test_upgrade_tables_match_base_metadata_exactly() -> None:
    up = _run_offline_sql("upgrade", "head")
    created = [
        _table_parts(statement)
        for statement in up
        if statement.startswith("CREATE TABLE ") and "alembic_version" not in statement
    ]
    assert [name for name, _ in created] == EXPECTED_TABLES
    assert set(Base.metadata.tables) == set(EXPECTED_TABLES)

    for name, actual_items in created:
        assert actual_items == _expected_table_parts(name), name


def test_upgrade_indexes_match_base_metadata_exactly() -> None:
    up = _run_offline_sql("upgrade", "head")
    index_statements = {
        _normalize(statement)
        for statement in up
        if statement.startswith("CREATE ") and " INDEX " in statement
    }
    assert index_statements == _expected_index_statements()


def test_upgrade_contains_generated_checks_partial_indexes_and_ondelete() -> None:
    up = _run_offline_sql("upgrade", "head")
    tickets = next(
        statement for statement in up if statement.startswith("CREATE TABLE tickets ")
    )
    assert "GENERATED ALWAYS AS ('MQ-' || sequence::text) STORED" in tickets
    assert "GENERATED ALWAYS AS (reason_key = 'URGENCE') STORED" in tickets

    lowered = "\n".join(up).lower()
    assert "lower(email)" in lowered
    assert "where status = 'ouverte'" in lowered
    assert "where status = 'en_consultation'" in lowered
    assert "where status in ('en_attente', 'appele', 'en_consultation')" in lowered
    assert "where patient_id is not null" in lowered
    assert "where doctor_id is not null" in lowered
    assert "is_emergency desc" in lowered
    assert "created_at desc" in lowered
    assert "on delete restrict" in lowered
    assert "on delete set null" in lowered
    assert "ck_users_role_fk_consistent" in lowered
    assert "ck_consultation_days_lifecycle_consistent" in lowered


def test_downgrade_removes_every_index_and_table() -> None:
    down = _run_offline_sql("downgrade", f"{REVISION}:base")
    dropped_tables = [
        re.search(r"DROP TABLE (.+)", statement).group(1)
        for statement in down
        if statement.startswith("DROP TABLE ")
    ]
    assert dropped_tables == [
        "tickets",
        "consultation_days",
        "users",
        "doctors",
        "specialties",
        "patients",
        "alembic_version",
    ]

    dropped_indexes = {
        re.search(r"DROP INDEX (.+)", statement).group(1)
        for statement in down
        if statement.startswith("DROP INDEX ")
    }
    expected_names = {
        index.name for table in Base.metadata.tables.values() for index in table.indexes
    }
    assert dropped_indexes == expected_names
