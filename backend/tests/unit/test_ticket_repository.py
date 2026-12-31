"""Unit tests for ticket repository (statement inspection, no real DB)."""

from __future__ import annotations

import uuid

from app.repositories import ticket_repository as repo
from tests.unit.fakes import QueryRecordingSession


def test_get_open_day_for_update_locks_open_day_row() -> None:
    session = QueryRecordingSession()
    assert repo.get_open_day_for_update(session) is None  # type: ignore[arg-type]

    assert len(session.statements) == 1
    sql = session.statements[0]
    assert "FROM consultation_days" in sql
    assert "consultation_days.status = 'OUVERTE'" in sql
    assert "FOR UPDATE" in sql


def test_get_max_sequence_global_uses_max_over_all_tickets() -> None:
    session = QueryRecordingSession(scalar_result=2450)
    assert repo.get_max_sequence_global(session) == 2450  # type: ignore[arg-type]

    sql = session.statements[0]
    assert "max(tickets.sequence)" in sql.lower()
    assert "FROM tickets" in sql
    # global: must NOT be scoped to a day
    assert "day_id" not in sql.lower()
    assert "WHERE" not in sql.upper()


def test_get_max_sequence_global_returns_zero_when_no_tickets() -> None:
    session = QueryRecordingSession(scalar_result=None)
    assert repo.get_max_sequence_global(session) == 0  # type: ignore[arg-type]


def test_has_active_ticket_for_patient_day_filters_active_statuses() -> None:
    day_id = uuid.uuid4()
    patient_id = uuid.uuid4()
    session = QueryRecordingSession(scalar_result=None)

    assert (
        repo.has_active_ticket_for_patient_day(
            session, day_id=day_id, patient_id=patient_id  # type: ignore[arg-type]
        )
        is False
    )
    sql = session.statements[0]
    assert "FROM tickets" in sql
    assert f"tickets.day_id = '{day_id}'" in sql
    assert f"tickets.patient_id = '{patient_id}'" in sql
    assert "EN_ATTENTE" in sql
    assert "APPELE" in sql
    assert "EN_CONSULTATION" in sql


def test_get_ticket_by_id_for_update_locks_and_refreshes_row() -> None:
    session = QueryRecordingSession()
    ticket_id = uuid.uuid4()

    assert repo.get_ticket_by_id_for_update(session, ticket_id) is None  # type: ignore[arg-type]

    assert len(session.statements) == 1
    sql = session.statements[0]
    assert "FROM tickets" in sql
    assert f"tickets.id = '{ticket_id}'" in sql
    assert "FOR UPDATE" in sql
    # execution option is set on the statement (populate_existing=True)
    assert session.executed_options[-1].get("populate_existing") is True


def test_has_active_consultation_for_doctor_filters_and_excludes_self() -> None:
    day_id = uuid.uuid4()
    doctor_id = uuid.uuid4()
    ticket_id = uuid.uuid4()
    session = QueryRecordingSession(scalar_result=None)

    assert (
        repo.has_active_consultation_for_doctor(
            session,  # type: ignore[arg-type]
            day_id=day_id,
            doctor_id=doctor_id,
            exclude_ticket_id=ticket_id,
        )
        is False
    )
    sql = session.statements[0]
    assert "FROM tickets" in sql
    assert f"tickets.day_id = '{day_id}'" in sql
    assert f"tickets.doctor_id = '{doctor_id}'" in sql
    assert "EN_CONSULTATION" in sql
    assert f"tickets.id != '{ticket_id}'" in sql or "tickets.id <>" in sql


def test_get_ticket_day_id_reads_only_day_id_without_lock() -> None:
    session = QueryRecordingSession(scalar_result=None)
    ticket_id = uuid.uuid4()

    assert repo.get_ticket_day_id(session, ticket_id) is None  # type: ignore[arg-type]
    sql = session.statements[0]
    assert "tickets.day_id" in sql
    # should not load the full row / lock
    assert "FOR UPDATE" not in sql
    assert "tickets.status" not in sql
    assert "tickets.reason_key" not in sql
