"""Unit tests for consultation day schemas (no database required)."""

from datetime import UTC, date, datetime
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.models import ConsultationDay
from app.schemas.consultation_day import (
    DAY_LABELS,
    DayCreate,
    DayPublic,
    DayStats,
    day_label,
)


def test_day_create_accepts_iso_date_and_snake_case_field() -> None:
    assert DayCreate.model_validate({"date": "2026-12-30"}).date == date(2026, 12, 30)
    assert DayCreate(date=date(2026, 12, 30)).date == date(2026, 12, 30)


@pytest.mark.parametrize(
    "payload", [{}, {"date": "2026-13-40"}, {"date": "not-a-date"}]
)
def test_day_create_rejects_invalid_dates(payload: dict) -> None:
    with pytest.raises(ValidationError):
        DayCreate.model_validate(payload)


def test_day_stats_defaults_and_camel_case_serialization() -> None:
    stats = DayStats(waiting=2, in_consultation=1)
    assert stats.total == 0  # computed by the repository, not inferred by Pydantic
    data = DayStats(total=3, waiting=2, called=0, in_consultation=1).model_dump(
        by_alias=True
    )
    assert data == {
        "total": 3,
        "waiting": 2,
        "called": 0,
        "inConsultation": 1,
        "completed": 0,
        "absent": 0,
    }


@pytest.mark.parametrize("field", ["total", "waiting", "in_consultation"])
def test_day_stats_rejects_negative_counts(field: str) -> None:
    with pytest.raises(ValidationError):
        DayStats(**{field: -1})


def test_day_public_serializes_camel_case_from_orm_object() -> None:
    day_id = uuid4()
    opened_by = uuid4()
    opened_at = datetime(2026, 12, 30, 8, 0, tzinfo=UTC)
    closed_at = datetime(2026, 12, 30, 17, 0, tzinfo=UTC)
    day = ConsultationDay(
        id=day_id,
        date=date(2026, 12, 30),
        status="FERMEE",
        opened_at=opened_at,
        closed_at=closed_at,
        opened_by=opened_by,
    )
    stats = DayStats(total=2, waiting=1, called=0, completed=1)

    data = DayPublic.model_validate(
        {**day.__dict__, "label": day_label(day.status), "stats": stats}
    ).model_dump(by_alias=True)

    assert set(data) == {
        "id",
        "date",
        "status",
        "openedAt",
        "closedAt",
        "openedBy",
        "label",
        "stats",
    }
    assert data["id"] == day_id
    assert data["date"] == date(2026, 12, 30)
    assert data["openedAt"] == opened_at
    assert data["closedAt"] == closed_at
    assert data["openedBy"] == opened_by
    assert data["label"] == "Journée clôturée"
    assert data["stats"]["inConsultation"] == 0
    assert data["stats"]["total"] == 2


def test_day_public_optional_timestamps_and_default_stats() -> None:
    data = DayPublic(
        id=uuid4(),
        date=date(2026, 12, 30),
        status="PLANIFIEE",
        label="Journée planifiée",
    ).model_dump(by_alias=True)
    assert data["openedAt"] is None
    assert data["closedAt"] is None
    assert data["openedBy"] is None
    assert data["stats"] == DayStats().model_dump(by_alias=True)


def test_day_labels_match_frontend_mock() -> None:
    assert DAY_LABELS == {
        "PLANIFIEE": "Journée planifiée",
        "OUVERTE": "Journée en cours",
        "FERMEE": "Journée clôturée",
    }
    assert day_label("OUVERTE") == "Journée en cours"
    assert day_label("UNKNOWN") == ""
