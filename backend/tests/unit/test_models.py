"""Metadata tests for the ORM models (no database connection required)."""

import pytest
from sqlalchemy import Computed, UniqueConstraint
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import class_mapper, configure_mappers
from sqlalchemy.schema import CreateIndex, CreateTable
from sqlalchemy.types import Uuid

from app.models import (
    NAMING_CONVENTION,
    Base,
    ConsultationDay,
    Doctor,
    Patient,
    Specialty,
    Ticket,
    User,
)

PG = postgresql.dialect()
ALL_MODELS = [Patient, Specialty, Doctor, User, ConsultationDay, Ticket]


def _pg_type(column: object) -> str:
    return str(column.type.compile(dialect=PG))  # type: ignore[attr-defined]


def test_metadata_has_exactly_six_tables_and_configures_relationships() -> None:
    configure_mappers()
    assert set(Base.metadata.tables) == {
        "patients",
        "specialties",
        "doctors",
        "users",
        "consultation_days",
        "tickets",
    }
    assert Base.metadata.naming_convention == NAMING_CONVENTION


@pytest.mark.parametrize("model", ALL_MODELS)
def test_primary_key_is_uuid_with_client_and_server_defaults(model: type) -> None:
    column = model.__table__.c.id  # type: ignore[attr-defined]
    assert isinstance(column.type, Uuid)
    assert column.primary_key is True
    assert column.nullable is False
    assert column.default is not None and callable(column.default.arg)
    assert "gen_random_uuid()" in str(column.server_default.arg)


EXPECTED_COLUMNS = {
    "patients": [
        ("id", "UUID", False),
        ("full_name", "VARCHAR(120)", False),
        ("phone", "VARCHAR(32)", False),
        ("created_at", "TIMESTAMP WITH TIME ZONE", False),
    ],
    "specialties": [
        ("id", "UUID", False),
        ("code", "VARCHAR(16)", False),
        ("name_fr", "VARCHAR(120)", False),
        ("name_ar", "VARCHAR(120)", False),
        ("default_reason", "VARCHAR(20)", False),
        ("default_duration_minutes", "SMALLINT", False),
    ],
    "doctors": [
        ("id", "UUID", False),
        ("full_name", "VARCHAR(120)", False),
        ("specialty_id", "UUID", False),
        ("room", "VARCHAR(60)", False),
        ("created_at", "TIMESTAMP WITH TIME ZONE", False),
    ],
    "users": [
        ("id", "UUID", False),
        ("full_name", "VARCHAR(120)", False),
        ("email", "VARCHAR(255)", False),
        ("password_hash", "VARCHAR(255)", False),
        ("role", "VARCHAR(20)", False),
        ("patient_id", "UUID", True),
        ("doctor_id", "UUID", True),
        ("created_at", "TIMESTAMP WITH TIME ZONE", False),
    ],
    "consultation_days": [
        ("id", "UUID", False),
        ("date", "DATE", False),
        ("status", "VARCHAR(20)", False),
        ("opened_at", "TIMESTAMP WITH TIME ZONE", True),
        ("closed_at", "TIMESTAMP WITH TIME ZONE", True),
        ("opened_by", "UUID", True),
    ],
    "tickets": [
        ("id", "UUID", False),
        ("sequence", "INTEGER", False),
        ("number", "VARCHAR(16)", False),
        ("day_id", "UUID", False),
        ("patient_id", "UUID", False),
        ("doctor_id", "UUID", False),
        ("specialty_id", "UUID", False),
        ("reason_key", "VARCHAR(20)", False),
        ("status", "VARCHAR(20)", False),
        ("is_emergency", "BOOLEAN", False),
        ("delay_minutes", "INTEGER", False),
        ("created_at", "TIMESTAMP WITH TIME ZONE", False),
        ("called_at", "TIMESTAMP WITH TIME ZONE", True),
        ("consultation_started_at", "TIMESTAMP WITH TIME ZONE", True),
        ("completed_at", "TIMESTAMP WITH TIME ZONE", True),
        ("absence_marked_at", "TIMESTAMP WITH TIME ZONE", True),
    ],
}


@pytest.mark.parametrize("table_name,expected", list(EXPECTED_COLUMNS.items()))
def test_columns_match_diagram(table_name: str, expected: list[tuple]) -> None:
    table = Base.metadata.tables[table_name]
    actual = [
        (column.name, _pg_type(column), column.nullable) for column in table.columns
    ]
    assert actual == expected


def test_column_defaults_match_diagram() -> None:
    assert Patient.__table__.c.phone.default.arg == ""
    assert Doctor.__table__.c.room.default.arg == ""
    assert ConsultationDay.__table__.c.status.default.arg == "PLANIFIEE"
    assert Ticket.__table__.c.status.default.arg == "EN_ATTENTE"
    assert Ticket.__table__.c.delay_minutes.default.arg == 0
    for model in ALL_MODELS:
        if "created_at" in model.__table__.c:
            assert "now()" in str(model.__table__.c.created_at.server_default.arg)


def test_foreign_keys_and_ondelete_actions() -> None:
    actual = {
        (
            fk.parent.table.name,
            fk.parent.name,
            fk.column.table.name,
            fk.column.name,
            fk.ondelete,
        )
        for table in Base.metadata.tables.values()
        for fk in table.foreign_keys
    }
    assert actual == {
        ("doctors", "specialty_id", "specialties", "id", "RESTRICT"),
        ("users", "patient_id", "patients", "id", "RESTRICT"),
        ("users", "doctor_id", "doctors", "id", "RESTRICT"),
        ("consultation_days", "opened_by", "users", "id", "SET NULL"),
        ("tickets", "day_id", "consultation_days", "id", "RESTRICT"),
        ("tickets", "patient_id", "patients", "id", "RESTRICT"),
        ("tickets", "doctor_id", "doctors", "id", "RESTRICT"),
        ("tickets", "specialty_id", "specialties", "id", "RESTRICT"),
    }


EXPECTED_RELATIONSHIPS = [
    ("Patient", "user", "User", "patient", False),
    ("Doctor", "user", "User", "doctor", False),
    ("User", "patient", "Patient", "user", False),
    ("User", "doctor", "Doctor", "user", False),
    ("User", "opened_days", "ConsultationDay", "opened_by_user", True),
    ("ConsultationDay", "opened_by_user", "User", "opened_days", False),
    ("ConsultationDay", "tickets", "Ticket", "day", True),
    ("Ticket", "day", "ConsultationDay", "tickets", False),
    ("Specialty", "doctors", "Doctor", "specialty", True),
    ("Doctor", "specialty", "Specialty", "doctors", False),
    ("Specialty", "tickets", "Ticket", "specialty", True),
    ("Ticket", "specialty", "Specialty", "tickets", False),
    ("Patient", "tickets", "Ticket", "patient", True),
    ("Ticket", "patient", "Patient", "tickets", False),
    ("Doctor", "tickets", "Ticket", "doctor", True),
    ("Ticket", "doctor", "Doctor", "tickets", False),
]


@pytest.mark.parametrize(
    "owner,attribute,target,back_populates,uselist", EXPECTED_RELATIONSHIPS
)
def test_relationships_and_cardinalities(
    owner: str, attribute: str, target: str, back_populates: str, uselist: bool
) -> None:
    mapper = class_mapper(next(m for m in ALL_MODELS if m.__name__ == owner))
    relation = mapper.relationships[attribute]
    assert relation.mapper.class_.__name__ == target
    assert relation.back_populates == back_populates
    assert relation.uselist is uselist


PARENT_RELATIONSHIPS = [
    ("Patient", "user", "users.patient_id", "RESTRICT"),
    ("Patient", "tickets", "tickets.patient_id", "RESTRICT"),
    ("Doctor", "user", "users.doctor_id", "RESTRICT"),
    ("Doctor", "tickets", "tickets.doctor_id", "RESTRICT"),
    ("User", "opened_days", "consultation_days.opened_by", "SET NULL"),
    ("Specialty", "doctors", "doctors.specialty_id", "RESTRICT"),
    ("Specialty", "tickets", "tickets.specialty_id", "RESTRICT"),
    ("ConsultationDay", "tickets", "tickets.day_id", "RESTRICT"),
]


@pytest.mark.parametrize("owner,attribute,fk_column,ondelete", PARENT_RELATIONSHIPS)
def test_parent_relationships_delegate_deletes_to_postgres(
    owner: str, attribute: str, fk_column: str, ondelete: str
) -> None:
    mapper = class_mapper(next(m for m in ALL_MODELS if m.__name__ == owner))
    assert mapper.relationships[attribute].passive_deletes == "all"
    table_name, column_name = fk_column.split(".")
    fks = Base.metadata.tables[table_name].c[column_name].foreign_keys
    assert len(fks) == 1
    assert next(iter(fks)).ondelete == ondelete


def test_child_relationships_do_not_set_passive_deletes() -> None:
    parent_pairs = {(owner, attribute) for owner, attribute, *_ in PARENT_RELATIONSHIPS}
    child_pairs = [
        (owner, attribute)
        for owner, attribute, *_rest in EXPECTED_RELATIONSHIPS
        if (owner, attribute) not in parent_pairs
    ]
    assert len(child_pairs) == 8
    for owner, attribute in child_pairs:
        mapper = class_mapper(next(m for m in ALL_MODELS if m.__name__ == owner))
        assert mapper.relationships[attribute].passive_deletes is False


EXPECTED_CHECKS = {
    "specialties": {
        "ck_specialties_default_reason_valid": "default_reason IN",
        "ck_specialties_default_duration_positive": "default_duration_minutes > 0",
    },
    "users": {
        "ck_users_role_valid": "role IN",
        "ck_users_role_fk_consistent": "role = 'PATIENT'",
    },
    "consultation_days": {
        "ck_consultation_days_status_valid": "status IN",
        "ck_consultation_days_lifecycle_consistent": "status = 'FERMEE'",
    },
    "tickets": {
        "ck_tickets_sequence_positive": "sequence > 0",
        "ck_tickets_delay_range": "delay_minutes BETWEEN 0 AND 120",
        "ck_tickets_status_valid": "EN_CONSULTATION",
        "ck_tickets_reason_valid": "reason_key IN",
    },
}


@pytest.mark.parametrize("table_name,expected", list(EXPECTED_CHECKS.items()))
def test_check_constraints(table_name: str, expected: dict[str, str]) -> None:
    checks = {
        constraint.name: str(constraint.sqltext)
        for constraint in Base.metadata.tables[table_name].constraints
        if constraint.__class__.__name__ == "CheckConstraint"
    }
    assert set(checks) == set(expected)
    for name, token in expected.items():
        assert token in checks[name]


def test_named_unique_constraints() -> None:
    expected = {
        ("specialties", "uq_specialty_code"): {"code"},
        ("consultation_days", "uq_day_date"): {"date"},
        ("tickets", "uq_ticket_day_sequence"): {"day_id", "sequence"},
    }
    actual = {
        (table.name, constraint.name): {column.name for column in constraint.columns}
        for table in Base.metadata.tables.values()
        for constraint in table.constraints
        if isinstance(constraint, UniqueConstraint)
    }
    assert actual == expected


EXPECTED_INDEXES = {
    "uq_users_email_lower": ("users", True, ["lower(email)"], None),
    "uq_user_patient": ("users", True, ["patient_id"], "patient_id IS NOT NULL"),
    "uq_user_doctor": ("users", True, ["doctor_id"], "doctor_id IS NOT NULL"),
    "idx_doctors_specialty": ("doctors", False, ["specialty_id"], None),
    "uq_one_open_day": (
        "consultation_days",
        True,
        ["(true)"],
        "status = 'OUVERTE'",
    ),
    "idx_days_opened_by": ("consultation_days", False, ["opened_by"], None),
    "idx_tickets_queue": (
        "tickets",
        False,
        [
            "day_id",
            "doctor_id",
            "status",
            "is_emergency DESC",
            "created_at",
            "sequence",
        ],
        None,
    ),
    "idx_tickets_doctor": (
        "tickets",
        False,
        ["doctor_id", "day_id", "status"],
        None,
    ),
    "idx_tickets_patient_created": (
        "tickets",
        False,
        ["patient_id", "created_at DESC"],
        None,
    ),
    "uq_one_consultation": (
        "tickets",
        True,
        ["day_id", "doctor_id"],
        "status = 'EN_CONSULTATION'",
    ),
    "uq_active_patient_ticket": (
        "tickets",
        True,
        ["day_id", "patient_id"],
        "status IN ('EN_ATTENTE', 'APPELE', 'EN_CONSULTATION')",
    ),
    "idx_tickets_specialty": ("tickets", False, ["specialty_id"], None),
}


def test_indexes_and_partial_predicates() -> None:
    actual = {}
    for table in Base.metadata.tables.values():
        for index in table.indexes:
            where = index.dialect_options["postgresql"].get("where")
            actual[index.name] = (
                table.name,
                index.unique,
                [
                    (
                        expression.name
                        if hasattr(expression, "name")
                        else str(expression.compile(dialect=PG))
                    )
                    for expression in index.expressions
                ],
                str(where.compile(dialect=PG)) if where is not None else None,
            )
    assert actual == EXPECTED_INDEXES


def test_generated_columns_are_stored() -> None:
    number = Ticket.__table__.c.number.computed
    emergency = Ticket.__table__.c.is_emergency.computed
    assert isinstance(number, Computed) and number.persisted is True
    assert str(number.sqltext) == "'MQ-' || sequence::text"
    assert isinstance(emergency, Computed) and emergency.persisted is True
    assert str(emergency.sqltext) == "reason_key = 'URGENCE'"


def test_postgresql_ddl_compiles_without_connecting() -> None:
    tables = "\n".join(
        str(CreateTable(table).compile(dialect=PG))
        for table in Base.metadata.sorted_tables
    )
    indexes = "\n".join(
        str(CreateIndex(index).compile(dialect=PG))
        for table in Base.metadata.tables.values()
        for index in table.indexes
    )
    ddl = tables + "\n" + indexes
    assert "GENERATED ALWAYS AS ('MQ-' || sequence::text) STORED" in ddl
    assert "GENERATED ALWAYS AS (reason_key = 'URGENCE') STORED" in ddl
    assert (
        "CREATE UNIQUE INDEX uq_one_open_day ON consultation_days ((true)) "
        "WHERE status = 'OUVERTE'" in ddl
    )
    assert "ON DELETE SET NULL" in ddl
    assert "ON DELETE RESTRICT" in ddl
