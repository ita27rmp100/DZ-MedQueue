"""Unit tests for repositories (statements inspected without a database)."""

import uuid

from sqlalchemy.dialects import postgresql

from app.models import Patient, User
from app.repositories import patient_repository, user_repository

PG = postgresql.dialect()


class RecordingSession:
    """Minimal Session stand-in: records calls and compiles SELECT statements."""

    def __init__(self) -> None:
        self.statements: list[str] = []
        self.get_calls: list[tuple[type, object]] = []
        self.added: list[object] = []

    def scalar(self, statement) -> None:
        self.statements.append(
            str(statement.compile(dialect=PG, compile_kwargs={"literal_binds": True}))
        )
        return None

    def get(self, model: type, ident: object) -> None:
        self.get_calls.append((model, ident))
        return None

    def add(self, obj: object) -> None:
        self.added.append(obj)


def test_get_by_email_lower_uses_functional_index_expression() -> None:
    session = RecordingSession()
    result = user_repository.get_by_email_lower(session, "  Amina@MedQueue.DZ ")
    assert result is None
    assert len(session.statements) == 1
    sql = session.statements[0]
    assert "SELECT" in sql
    assert "FROM users" in sql
    assert "lower(users.email)" in sql
    assert "'amina@medqueue.dz'" in sql


def test_get_by_id_uses_primary_key_lookup() -> None:
    session = RecordingSession()
    user_id = uuid.uuid4()
    result = user_repository.get_by_id(session, user_id)  # type: ignore[arg-type]
    assert result is None
    assert session.get_calls == [(User, user_id)]
    assert session.statements == []


def test_add_methods_do_not_emit_sql_or_commit() -> None:
    session = RecordingSession()
    patient = Patient(full_name="Amina", phone="+2135")
    user = User(
        full_name="Amina",
        email="amina@medqueue.dz",
        password_hash="hashed",
        role="PATIENT",
    )

    assert patient_repository.add(session, patient) is patient  # type: ignore[arg-type]
    assert user_repository.add(session, user) is user  # type: ignore[arg-type]

    assert session.statements == []
    assert session.get_calls == []
    assert session.added == [patient, user]
