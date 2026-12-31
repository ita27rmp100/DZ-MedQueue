"""Unit tests for the consultation day service without a database."""

from __future__ import annotations

import types
import uuid
from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy.exc import IntegrityError

from app.core.errors import AppError
from app.models import ConsultationDay, User
from app.schemas.consultation_day import DayCreate, DayStats
from app.services import consultation_day_service as service
from tests.unit.fakes import RecordingSession


def _user(role: str = "SECRETARY", *, doctor_id=None, patient_id=None) -> User:
    return User(
        id=uuid.uuid4(),
        full_name="Meriem Cherif",
        email="secretariat@medqueue.dz",
        password_hash="hashed",
        role=role,
        doctor_id=doctor_id,
        patient_id=patient_id,
    )


def _day(
    status: str = "PLANIFIEE", *, day_date: date = date(2026, 12, 30)
) -> ConsultationDay:
    return ConsultationDay(id=uuid.uuid4(), date=day_date, status=status)


def _integrity_error(constraint: str) -> IntegrityError:
    orig = types.SimpleNamespace(diag=types.SimpleNamespace(constraint_name=constraint))
    return IntegrityError("INSERT/UPDATE ...", {}, orig)


def test_list_days_uses_one_grouped_stats_query_with_viewer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    first = _day("FERMEE", day_date=date(2026, 12, 30))
    second = _day("PLANIFIEE", day_date=date(2026, 12, 29))
    viewer = _user("PATIENT", patient_id=uuid.uuid4())
    calls: list[tuple[list[uuid.UUID], User]] = []
    monkeypatch.setattr(service.day_repo, "list_ordered", lambda _s: [first, second])
    monkeypatch.setattr(
        service.day_repo,
        "get_stats_by_days",
        lambda _s, *, day_ids, viewer: calls.append((list(day_ids), viewer))
        or {
            first.id: DayStats(total=2, completed=2),
            second.id: DayStats(),
        },
    )
    monkeypatch.setattr(
        service.day_repo,
        "get_stats_by_day",
        lambda *_a, **_k: pytest.fail("list_days must not issue N+1 queries"),
    )
    session = RecordingSession()

    result = service.list_days(session, viewer)  # type: ignore[arg-type]

    assert len(result) == 2
    assert calls == [([first.id, second.id], viewer)]
    assert result[0].model_dump(by_alias=True) == {
        "id": first.id,
        "date": date(2026, 12, 30),
        "status": "FERMEE",
        "openedAt": None,
        "closedAt": None,
        "openedBy": None,
        "label": "Journée clôturée",
        "stats": {
            "total": 2,
            "waiting": 0,
            "called": 0,
            "inConsultation": 0,
            "completed": 2,
            "absent": 0,
        },
    }
    assert result[1].label == "Journée planifiée"
    assert result[1].stats.total == 0
    assert session.commits == 0


def test_create_day_creates_planned_day_without_opener(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    actor = _user()
    seen_dates: list[date] = []
    monkeypatch.setattr(
        service.day_repo,
        "get_by_date",
        lambda _s, value: seen_dates.append(value),
    )
    monkeypatch.setattr(
        service.day_repo, "get_stats_by_day", lambda _s, *, day_id, viewer: DayStats()
    )
    session = RecordingSession()

    result = service.create_day(DayCreate(date=date(2026, 12, 30)), session, actor)  # type: ignore[arg-type]

    assert seen_dates == [date(2026, 12, 30)]
    assert len(session.added) == 1
    day = session.added[0]
    assert isinstance(day, ConsultationDay)
    assert day.status == "PLANIFIEE"
    assert day.opened_at is None
    assert day.closed_at is None
    assert day.opened_by is None
    assert session.commits == 1
    assert session.rollbacks == 0
    assert result.id == day.id
    assert result.status == "PLANIFIEE"
    assert result.label == "Journée planifiée"
    assert result.opened_by is None
    assert result.stats == DayStats()


def test_create_day_rejects_existing_date_without_writing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(service.day_repo, "get_by_date", lambda _s, _d: _day())
    session = RecordingSession()

    with pytest.raises(AppError) as exc_info:
        service.create_day(DayCreate(date=date(2026, 12, 30)), session, _user())  # type: ignore[arg-type]

    assert (exc_info.value.status_code, exc_info.value.detail) == (
        409,
        "DAY_ALREADY_EXISTS",
    )
    assert session.added == []
    assert session.commits == 0
    assert session.rollbacks == 0


def test_create_day_maps_unique_date_race_to_409_and_rolls_back(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(service.day_repo, "get_by_date", lambda _s, _d: None)
    session = RecordingSession(commit_error=_integrity_error("uq_day_date"))

    with pytest.raises(AppError) as exc_info:
        service.create_day(DayCreate(date=date(2026, 12, 30)), session, _user())  # type: ignore[arg-type]

    assert (exc_info.value.status_code, exc_info.value.detail) == (
        409,
        "DAY_ALREADY_EXISTS",
    )
    assert session.rollbacks == 1


def test_create_day_maps_unique_date_race_from_orig_message(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(service.day_repo, "get_by_date", lambda _s, _d: None)
    orig = Exception('duplicate key value violates unique constraint "uq_day_date"')
    session = RecordingSession(commit_error=IntegrityError("INSERT ...", {}, orig))

    with pytest.raises(AppError) as exc_info:
        service.create_day(DayCreate(date=date(2026, 12, 30)), session, _user())  # type: ignore[arg-type]

    assert (exc_info.value.status_code, exc_info.value.detail) == (
        409,
        "DAY_ALREADY_EXISTS",
    )
    assert session.rollbacks == 1


@pytest.mark.parametrize(
    "constraint", ["uq_one_open_day", "lifecycle_consistent", "consultation_days_pkey"]
)
def test_create_day_does_not_map_other_integrity_errors_to_409(
    monkeypatch: pytest.MonkeyPatch, constraint: str
) -> None:
    monkeypatch.setattr(service.day_repo, "get_by_date", lambda _s, _d: None)
    session = RecordingSession(commit_error=_integrity_error(constraint))

    with pytest.raises(IntegrityError) as exc_info:
        service.create_day(DayCreate(date=date(2026, 12, 30)), session, _user())  # type: ignore[arg-type]

    assert exc_info.value.orig.diag.constraint_name == constraint  # type: ignore[attr-defined]
    assert session.rollbacks == 1


def test_create_day_rolls_back_on_unexpected_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(service.day_repo, "get_by_date", lambda _s, _d: None)
    session = RecordingSession(commit_error=RuntimeError("boom"))

    with pytest.raises(RuntimeError):
        service.create_day(DayCreate(date=date(2026, 12, 30)), session, _user())  # type: ignore[arg-type]
    assert session.rollbacks == 1


def test_open_day_records_opener_and_timestamp(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    day = _day("PLANIFIEE")
    actor = _user()
    locked: list[uuid.UUID] = []
    monkeypatch.setattr(
        service.day_repo,
        "get_by_id_for_update",
        lambda _s, day_id: locked.append(day_id) or day,
    )
    monkeypatch.setattr(service.day_repo, "get_open_day", lambda _s: None)
    monkeypatch.setattr(
        service.day_repo,
        "get_stats_by_day",
        lambda _s, *, day_id, viewer: DayStats(total=2, waiting=2),
    )
    session = RecordingSession()

    result = service.open_day(day.id, session, actor)  # type: ignore[arg-type]

    assert locked == [day.id]
    assert day.status == "OUVERTE"
    assert day.opened_at is not None and day.opened_at.tzinfo == UTC
    assert day.opened_by == actor.id
    assert day.closed_at is None
    assert session.commits == 1
    assert session.rollbacks == 0
    assert result.status == "OUVERTE"
    assert result.label == "Journée en cours"
    assert result.opened_at == day.opened_at
    assert result.opened_by == actor.id
    assert result.stats.total == 2


def test_open_day_returns_404_for_unknown_day(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(service.day_repo, "get_by_id_for_update", lambda _s, _id: None)
    monkeypatch.setattr(
        service.day_repo,
        "get_open_day",
        lambda *_a, **_k: pytest.fail("get_open_day must not run for a missing day"),
    )
    session = RecordingSession()

    with pytest.raises(AppError) as exc_info:
        service.open_day(uuid.uuid4(), session, _user())  # type: ignore[arg-type]

    assert (exc_info.value.status_code, exc_info.value.detail) == (404, "NOT_FOUND")
    assert session.commits == 0
    assert session.rollbacks == 1


@pytest.mark.parametrize(
    ("status", "detail"),
    [("OUVERTE", "DAY_ALREADY_OPEN"), ("FERMEE", "DAY_CLOSED")],
)
def test_open_day_rejects_invalid_transitions(
    monkeypatch: pytest.MonkeyPatch, status: str, detail: str
) -> None:
    day = _day(status)
    monkeypatch.setattr(service.day_repo, "get_by_id_for_update", lambda _s, _id: day)
    session = RecordingSession()

    with pytest.raises(AppError) as exc_info:
        service.open_day(day.id, session, _user())  # type: ignore[arg-type]

    assert (exc_info.value.status_code, exc_info.value.detail) == (409, detail)
    assert day.status == status
    assert session.commits == 0
    assert session.rollbacks == 1


def test_open_day_rejects_second_open_day(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    planned = _day("PLANIFIEE")
    monkeypatch.setattr(
        service.day_repo, "get_by_id_for_update", lambda _s, _id: planned
    )
    monkeypatch.setattr(
        service.day_repo,
        "get_open_day",
        lambda _s: _day("OUVERTE", day_date=date(2026, 12, 29)),
    )
    session = RecordingSession()

    with pytest.raises(AppError) as exc_info:
        service.open_day(planned.id, session, _user())  # type: ignore[arg-type]

    assert (exc_info.value.status_code, exc_info.value.detail) == (
        409,
        "DAY_ALREADY_OPEN",
    )
    assert planned.status == "PLANIFIEE"
    assert planned.opened_by is None
    assert session.commits == 0
    assert session.rollbacks == 1


def test_open_day_maps_concurrent_open_day_conflict_to_409(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        service.day_repo, "get_by_id_for_update", lambda _s, _id: _day("PLANIFIEE")
    )
    monkeypatch.setattr(service.day_repo, "get_open_day", lambda _s: None)
    session = RecordingSession(commit_error=_integrity_error("uq_one_open_day"))

    with pytest.raises(AppError) as exc_info:
        service.open_day(uuid.uuid4(), session, _user())  # type: ignore[arg-type]

    assert (exc_info.value.status_code, exc_info.value.detail) == (
        409,
        "DAY_ALREADY_OPEN",
    )
    assert session.rollbacks == 1


def test_open_day_maps_concurrent_conflict_from_orig_message(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        service.day_repo, "get_by_id_for_update", lambda _s, _id: _day("PLANIFIEE")
    )
    monkeypatch.setattr(service.day_repo, "get_open_day", lambda _s: None)
    orig = Exception('duplicate key value violates unique constraint "uq_one_open_day"')
    session = RecordingSession(commit_error=IntegrityError("UPDATE ...", {}, orig))

    with pytest.raises(AppError) as exc_info:
        service.open_day(uuid.uuid4(), session, _user())  # type: ignore[arg-type]

    assert (exc_info.value.status_code, exc_info.value.detail) == (
        409,
        "DAY_ALREADY_OPEN",
    )
    assert session.rollbacks == 1


@pytest.mark.parametrize(
    "constraint", ["uq_day_date", "lifecycle_consistent", "consultation_days_pkey"]
)
def test_open_day_does_not_map_other_integrity_errors_to_409(
    monkeypatch: pytest.MonkeyPatch, constraint: str
) -> None:
    monkeypatch.setattr(
        service.day_repo, "get_by_id_for_update", lambda _s, _id: _day("PLANIFIEE")
    )
    monkeypatch.setattr(service.day_repo, "get_open_day", lambda _s: None)
    session = RecordingSession(commit_error=_integrity_error(constraint))

    with pytest.raises(IntegrityError) as exc_info:
        service.open_day(uuid.uuid4(), session, _user())  # type: ignore[arg-type]

    assert exc_info.value.orig.diag.constraint_name == constraint  # type: ignore[attr-defined]
    assert session.rollbacks == 1


def test_close_day_marks_day_closed_and_keeps_opener(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    opened_at = datetime.now(UTC) - timedelta(minutes=30)
    opener = _user()
    day = _day("OUVERTE")
    day.opened_at = opened_at
    day.opened_by = opener.id
    locked: list[uuid.UUID] = []
    bulk_calls: list[dict[str, object]] = []
    monkeypatch.setattr(
        service.day_repo,
        "get_by_id_for_update",
        lambda _s, day_id: locked.append(day_id) or day,
    )
    monkeypatch.setattr(
        service.day_repo, "has_in_progress_consultation", lambda _s, _id: False
    )
    monkeypatch.setattr(
        service.day_repo,
        "mark_waiting_called_absent",
        lambda _s, day_id, *, at, timestamp_field, statuses: bulk_calls.append(
            {
                "day_id": day_id,
                "at": at,
                "timestamp_field": timestamp_field,
                "statuses": tuple(statuses),
            }
        )
        or 2,
    )
    monkeypatch.setattr(
        service.day_repo,
        "get_stats_by_day",
        lambda _s, *, day_id, viewer: DayStats(total=2, completed=2),
    )
    session = RecordingSession()

    result = service.close_day(day.id, session, opener)  # type: ignore[arg-type]

    assert locked == [day.id]
    assert len(bulk_calls) == 1
    assert bulk_calls[0]["day_id"] == day.id
    assert bulk_calls[0]["timestamp_field"] == "absence_marked_at"
    assert bulk_calls[0]["statuses"] == ("EN_ATTENTE", "APPELE")
    assert bulk_calls[0]["at"] == day.closed_at
    assert day.status == "FERMEE"
    assert day.closed_at is not None and day.closed_at.tzinfo == UTC
    assert day.closed_at >= opened_at
    assert day.opened_at == opened_at
    assert day.opened_by == opener.id
    assert session.commits == 1
    assert session.rollbacks == 0
    assert result.status == "FERMEE"
    assert result.label == "Journée clôturée"
    assert result.closed_at == day.closed_at
    assert result.opened_by == opener.id
    assert result.stats == DayStats(total=2, completed=2)


@pytest.mark.parametrize(
    ("status", "detail"),
    [(None, "NOT_FOUND"), ("PLANIFIEE", "DAY_NOT_OPEN"), ("FERMEE", "DAY_NOT_OPEN")],
)
def test_close_day_rejects_missing_and_non_open_days(
    monkeypatch: pytest.MonkeyPatch, status: str | None, detail: str
) -> None:
    day = _day(status) if status is not None else None
    monkeypatch.setattr(service.day_repo, "get_by_id_for_update", lambda _s, _id: day)
    session = RecordingSession()

    with pytest.raises(AppError) as exc_info:
        service.close_day(uuid.uuid4(), session, _user())  # type: ignore[arg-type]

    assert (exc_info.value.status_code, exc_info.value.detail) == (
        404 if status is None else 409,
        detail,
    )
    assert session.commits == 0
    assert session.rollbacks == 1


def test_close_day_refuses_when_consultation_in_progress(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    day = _day("OUVERTE")
    monkeypatch.setattr(service.day_repo, "get_by_id_for_update", lambda _s, _id: day)
    monkeypatch.setattr(
        service.day_repo, "has_in_progress_consultation", lambda _s, _id: True
    )
    monkeypatch.setattr(
        service.day_repo,
        "mark_waiting_called_absent",
        lambda *_a, **_k: pytest.fail("bulk absence must not run on refusal"),
    )
    session = RecordingSession()

    with pytest.raises(AppError) as exc_info:
        service.close_day(day.id, session, _user())  # type: ignore[arg-type]

    assert (exc_info.value.status_code, exc_info.value.detail) == (
        409,
        "DAY_HAS_CONSULTATION_IN_PROGRESS",
    )
    assert day.status == "OUVERTE"
    assert day.closed_at is None
    assert session.commits == 0
    assert session.rollbacks == 1


def test_close_day_rolls_back_on_unexpected_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        service.day_repo, "get_by_id_for_update", lambda _s, _id: _day("OUVERTE")
    )
    monkeypatch.setattr(
        service.day_repo, "has_in_progress_consultation", lambda _s, _id: False
    )
    monkeypatch.setattr(
        service.day_repo, "mark_waiting_called_absent", lambda *_a, **_k: 0
    )
    session = RecordingSession(commit_error=RuntimeError("boom"))

    with pytest.raises(RuntimeError):
        service.close_day(uuid.uuid4(), session, _user())  # type: ignore[arg-type]
    assert session.rollbacks == 1
