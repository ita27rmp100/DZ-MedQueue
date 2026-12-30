"""In-memory Session stand-in for unit tests (never connects to a database)."""

import uuid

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
