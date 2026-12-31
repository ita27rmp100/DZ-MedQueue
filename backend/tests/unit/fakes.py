"""In-memory Session stand-in for unit tests (never connects to a database)."""

import uuid
from typing import Any

from sqlalchemy.dialects import postgresql

from app.models import Doctor, User


class RecordingSession:
    """Records add/commit/rollback and mimics SQLAlchemy's flush of UUID/FK."""

    def __init__(self, *, commit_error: Exception | None = None) -> None:
        self.added: list[object] = []
        self.commits = 0
        self.flushes = 0
        self.rollbacks = 0
        self.closed = False
        self.commit_error = commit_error

    def _sync(self) -> None:
        for obj in self.added:
            if getattr(obj, "id", None) is None:
                obj.id = uuid.uuid4()
        for obj in self.added:
            if isinstance(obj, Doctor) and obj.specialty is not None:
                obj.specialty_id = obj.specialty.id
            if isinstance(obj, User):
                if obj.patient is not None:
                    obj.patient_id = obj.patient.id
                if obj.doctor is not None:
                    obj.doctor_id = obj.doctor.id

    def add(self, obj: object) -> None:
        self.added.append(obj)

    def flush(self) -> None:
        self.flushes += 1
        self._sync()

    def commit(self) -> None:
        self.commits += 1
        if self.commit_error is not None:
            raise self.commit_error
        self._sync()

    def rollback(self) -> None:
        self.rollbacks += 1

    def close(self) -> None:
        self.closed = True


class _QueryResult:
    """Minimal stand-in for SQLAlchemy ScalarResult / Result."""

    def __init__(self, rows: list[Any]) -> None:
        self._rows = rows

    def all(self) -> list[Any]:
        return self._rows


class QueryRecordingSession:
    """Records compiled SQL and returns canned rows; deliberately has no commit."""

    PG = postgresql.dialect()

    def __init__(
        self,
        *,
        scalar_result: Any = None,
        scalars_result: list[Any] | None = None,
        rows: list[tuple[Any, ...]] | None = None,
    ) -> None:
        self.statements: list[str] = []
        self.get_calls: list[tuple[type, object]] = []
        self.added: list[object] = []
        self.scalar_result = scalar_result
        self.scalars_result = scalars_result if scalars_result is not None else []
        self.rows = rows
        self.executed_options: list[dict[str, Any]] = []

    def _record(self, statement: Any) -> str:
        sql = str(
            statement.compile(dialect=self.PG, compile_kwargs={"literal_binds": True})
        )
        self.statements.append(sql)
        return sql

    def scalar(self, statement: Any) -> Any:
        getter = getattr(statement, "get_execution_options", None)
        self.executed_options.append(getter() if getter else {})
        self._record(statement)
        return self.scalar_result

    def scalars(self, statement: Any) -> _QueryResult:
        self._record(statement)
        return _QueryResult(self.scalars_result)

    def execute(self, statement: Any) -> _QueryResult:
        sql = self._record(statement)
        # An SQL `false` predicate can never return rows in a real database.
        rows = [] if "false" in sql else list(self.rows or [])
        # Rows may carry an optional last element tagging their doctor/patient FK.
        for column in ("tickets.doctor_id", "tickets.patient_id"):
            marker = f"{column} = '"
            if marker in sql:
                expected = sql.split(marker, 1)[1].split("'", 1)[0]
                rows = [
                    row for row in rows if len(row) <= 3 or str(row[-1]) == expected
                ]
        expected_columns = 3 if "tickets.day_id, tickets.status, count(" in sql else 2
        return _QueryResult([tuple(row[:expected_columns]) for row in rows])

    def get(self, model: type, ident: object) -> Any:
        self.get_calls.append((model, ident))
        return None

    def add(self, obj: object) -> None:
        self.added.append(obj)
