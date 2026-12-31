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
