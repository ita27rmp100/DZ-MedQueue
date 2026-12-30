"""In-memory Session stand-in for unit tests (never connects to a database)."""

import uuid

from app.models import User


class RecordingSession:
    """Records add/commit/rollback and mimics SQLAlchemy's flush of UUID/FK."""

    def __init__(self, *, commit_error: Exception | None = None) -> None:
        self.added: list[object] = []
        self.commits = 0
        self.rollbacks = 0
        self.commit_error = commit_error

    def add(self, obj: object) -> None:
        self.added.append(obj)

    def commit(self) -> None:
        self.commits += 1
        if self.commit_error is not None:
            raise self.commit_error
        for obj in self.added:
            if getattr(obj, "id", None) is None:
                obj.id = uuid.uuid4()
        for obj in self.added:
            if isinstance(obj, User) and obj.patient is not None:
                obj.patient_id = obj.patient.id

    def rollback(self) -> None:
        self.rollbacks += 1
