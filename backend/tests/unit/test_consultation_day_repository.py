"""Unit tests for consultation day repository (statements inspected, no database)."""

import uuid
from datetime import date

from app.models import ConsultationDay, User
from app.repositories import consultation_day_repository as repo
from app.schemas.consultation_day import DayStats
from tests.unit.fakes import QueryRecordingSession


def _viewer(role: str, *, doctor_id=None, patient_id=None) -> User:
    return User(
        id=uuid.uuid4(),
        full_name="Viewer",
        email="viewer@medqueue.dz",
        password_hash="hashed",
        role=role,
        doctor_id=doctor_id,
        patient_id=patient_id,
    )


def test_get_by_id_uses_primary_key_lookup() -> None:
    session = QueryRecordingSession()
    day_id = uuid.uuid4()

    assert repo.get_by_id(session, day_id) is None  # type: ignore[arg-type]
    assert session.get_calls == [(ConsultationDay, day_id)]
    assert session.statements == []
    assert not hasattr(session, "commit")


def test_get_by_id_for_update_locks_the_target_row() -> None:
    session = QueryRecordingSession()
    day_id = uuid.uuid4()

    assert repo.get_by_id_for_update(session, day_id) is None  # type: ignore[arg-type]
    assert len(session.statements) == 1
    sql = session.statements[0]
    assert "SELECT" in sql
    assert "FROM consultation_days" in sql
    assert f"consultation_days.id = '{day_id}'" in sql
    assert "FOR UPDATE" in sql


def test_get_by_date_uses_unique_date_column() -> None:
    session = QueryRecordingSession()

    assert repo.get_by_date(session, date(2026, 12, 30)) is None  # type: ignore[arg-type]
    sql = session.statements[0]
    assert "FROM consultation_days" in sql
    assert "consultation_days.date = '2026-12-30'" in sql
    assert "FOR UPDATE" not in sql


def test_get_open_day_filters_on_open_status() -> None:
    session = QueryRecordingSession()

    assert repo.get_open_day(session) is None  # type: ignore[arg-type]
    sql = session.statements[0]
    assert "FROM consultation_days" in sql
    assert "consultation_days.status = 'OUVERTE'" in sql


def test_list_ordered_sorts_by_descending_date() -> None:
    first = ConsultationDay(id=uuid.uuid4(), date=date(2026, 12, 30))
    second = ConsultationDay(id=uuid.uuid4(), date=date(2026, 12, 29))
    session = QueryRecordingSession(scalars_result=[first, second])

    assert repo.list_ordered(session) == [first, second]  # type: ignore[arg-type]
    sql = session.statements[0]
    assert "FROM consultation_days" in sql
    assert "ORDER BY consultation_days.date DESC" in sql


def test_add_does_not_emit_sql_or_commit() -> None:
    session = QueryRecordingSession()
    day = ConsultationDay(id=uuid.uuid4(), date=date(2026, 12, 30))

    assert repo.add(session, day) is day  # type: ignore[arg-type]
    assert session.added == [day]
    assert session.statements == []
    assert not hasattr(session, "commit")


def test_stats_for_secretary_are_grouped_without_role_filter() -> None:
    session = QueryRecordingSession(
        rows=[
            ("EN_ATTENTE", 2),
            ("APPELE", 1),
            ("EN_CONSULTATION", 1),
            ("TERMINE", 3),
            ("ABSENT", 1),
        ]
    )
    day_id = uuid.uuid4()

    stats = repo.get_stats_by_day(session, day_id=day_id, viewer=_viewer("SECRETARY"))  # type: ignore[arg-type]

    assert stats == DayStats(
        total=8, waiting=2, called=1, in_consultation=1, completed=3, absent=1
    )
    assert len(session.statements) == 1
    sql = session.statements[0]
    assert "GROUP BY tickets.status" in sql
    assert f"tickets.day_id = '{day_id}'" in sql
    assert "tickets.doctor_id" not in sql
    assert "tickets.patient_id" not in sql


def test_stats_for_doctor_are_scoped_to_their_doctor_id() -> None:
    doctor_id = uuid.uuid4()
    session = QueryRecordingSession(rows=[("EN_ATTENTE", 2), ("TERMINE", 1)])
    day_id = uuid.uuid4()

    stats = repo.get_stats_by_day(
        session,  # type: ignore[arg-type]
        day_id=day_id,
        viewer=_viewer("DOCTOR", doctor_id=doctor_id),
    )

    assert stats == DayStats(total=3, waiting=2, completed=1)
    sql = session.statements[0]
    assert "GROUP BY tickets.status" in sql
    assert f"tickets.doctor_id = '{doctor_id}'" in sql
    assert "tickets.patient_id" not in sql


def test_stats_for_patient_are_scoped_to_their_patient_id() -> None:
    patient_id = uuid.uuid4()
    session = QueryRecordingSession(rows=[("EN_CONSULTATION", 1)])
    day_id = uuid.uuid4()

    stats = repo.get_stats_by_day(
        session,  # type: ignore[arg-type]
        day_id=day_id,
        viewer=_viewer("PATIENT", patient_id=patient_id),
    )

    assert stats == DayStats(total=1, in_consultation=1)
    sql = session.statements[0]
    assert "GROUP BY tickets.status" in sql
    assert f"tickets.patient_id = '{patient_id}'" in sql
    assert "tickets.doctor_id" not in sql


def test_stats_fail_closed_when_role_foreign_key_is_missing() -> None:
    day_id = uuid.uuid4()
    for viewer in (
        _viewer("DOCTOR"),
        _viewer("PATIENT"),
        _viewer("ADMIN"),
    ):
        session = QueryRecordingSession(rows=[("EN_ATTENTE", 5)])
        stats = repo.get_stats_by_day(session, day_id=day_id, viewer=viewer)  # type: ignore[arg-type]
        assert stats == DayStats()
        assert "false" in session.statements[0]


def test_stats_ignore_unknown_statuses_and_keep_total_consistent() -> None:
    session = QueryRecordingSession(rows=[("EN_ATTENTE", 2), ("UNEXPECTED", 99)])

    stats = repo.get_stats_by_day(
        session, day_id=uuid.uuid4(), viewer=_viewer("SECRETARY")  # type: ignore[arg-type]
    )
    assert stats == DayStats(total=2, waiting=2)
