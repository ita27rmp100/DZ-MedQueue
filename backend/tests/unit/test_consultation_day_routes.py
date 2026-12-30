"""Unit tests for consultation day HTTP routes (no database, no real JWT)."""

from __future__ import annotations

import uuid
from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import get_current_user, get_db
from app.core.errors import AppError
from app.main import create_app
from app.models import User
from app.schemas.consultation_day import DayPublic, DayStats
from app.services import consultation_day_service as service
from tests.unit.fakes import QueryRecordingSession


@pytest.fixture
def client() -> TestClient:
    app = create_app()
    app.dependency_overrides[get_db] = lambda: QueryRecordingSession()
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def _user(role: str) -> User:
    return User(
        id=uuid.uuid4(),
        full_name="Demo User",
        email="demo@medqueue.dz",
        password_hash="hashed",
        role=role,
    )


def _as_user(client: TestClient, user: User) -> None:
    client.app.dependency_overrides[get_current_user] = lambda: user


def _day_public(day_id: uuid.UUID, *, status: str = "PLANIFIEE") -> DayPublic:
    return DayPublic(
        id=day_id,
        date=date(2026, 12, 30),
        status=status,
        label="Journée planifiée" if status == "PLANIFIEE" else "Journée en cours",
        stats=DayStats(total=1, waiting=1),
    )


def test_get_consultation_days_requires_authentication(client: TestClient) -> None:
    response = client.get("/consultation-days")
    assert response.status_code == 401
    assert response.json() == {"detail": "UNAUTHORIZED"}


@pytest.mark.parametrize("role", ["PATIENT", "DOCTOR"])
def test_write_routes_forbid_non_secretaries(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, role: str
) -> None:
    _as_user(client, _user(role))
    monkeypatch.setattr(
        service,
        "create_day",
        lambda *_a, **_k: pytest.fail("service must not run without SECRETARY"),
    )
    monkeypatch.setattr(
        service,
        "open_day",
        lambda *_a, **_k: pytest.fail("service must not run without SECRETARY"),
    )
    monkeypatch.setattr(
        service,
        "close_day",
        lambda *_a, **_k: pytest.fail("service must not run without SECRETARY"),
    )
    day_id = uuid.uuid4()

    assert (
        client.post("/consultation-days", json={"date": "2026-12-30"}).status_code
        == 403
    )
    assert client.post(f"/consultation-days/{day_id}/open").status_code == 403
    assert client.post(f"/consultation-days/{day_id}/close").status_code == 403
    assert client.post("/consultation-days", json={"date": "2026-12-30"}).json() == {
        "detail": "FORBIDDEN"
    }


@pytest.mark.parametrize("role", ["SECRETARY", "DOCTOR", "PATIENT"])
def test_get_is_readable_by_all_authenticated_roles_and_passes_viewer(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, role: str
) -> None:
    viewer = _user(role)
    _as_user(client, viewer)
    day = _day_public(uuid.uuid4())
    seen: list[tuple[object, User]] = []
    monkeypatch.setattr(
        service,
        "list_days",
        lambda session, user: seen.append((session, user)) or [day],
    )

    response = client.get("/consultation-days")

    assert response.status_code == 200
    assert len(seen) == 1
    assert seen[0][1] is viewer
    assert isinstance(seen[0][0], QueryRecordingSession)
    assert response.json() == [
        {
            "id": str(day.id),
            "date": "2026-12-30",
            "status": "PLANIFIEE",
            "openedAt": None,
            "closedAt": None,
            "openedBy": None,
            "label": "Journée planifiée",
            "stats": {
                "total": 1,
                "waiting": 1,
                "called": 0,
                "inConsultation": 0,
                "completed": 0,
                "absent": 0,
            },
        }
    ]


def test_create_route_returns_day_directly_with_201(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    actor = _user("SECRETARY")
    _as_user(client, actor)
    day = _day_public(uuid.uuid4())
    calls: list[tuple[object, object, User]] = []
    monkeypatch.setattr(
        service,
        "create_day",
        lambda payload, session, user: calls.append((payload, session, user)) or day,
    )

    response = client.post("/consultation-days", json={"date": "2026-12-30"})

    assert response.status_code == 201
    assert "day" not in response.json()
    assert response.json()["id"] == str(day.id)
    assert response.json()["label"] == "Journée planifiée"
    assert calls[0][0].date == date(2026, 12, 30)
    assert calls[0][2] is actor
    assert isinstance(calls[0][1], QueryRecordingSession)


def test_open_and_close_routes_delegate_to_service(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    actor = _user("SECRETARY")
    _as_user(client, actor)
    day_id = uuid.uuid4()
    opened = _day_public(day_id, status="OUVERTE")
    closed = _day_public(day_id, status="FERMEE")
    calls: list[tuple[str, uuid.UUID, User]] = []
    monkeypatch.setattr(
        service,
        "open_day",
        lambda day_id, session, user: calls.append(("open", day_id, user)) or opened,
    )
    monkeypatch.setattr(
        service,
        "close_day",
        lambda day_id, session, user: calls.append(("close", day_id, user)) or closed,
    )

    opened_response = client.post(f"/consultation-days/{day_id}/open")
    closed_response = client.post(f"/consultation-days/{day_id}/close")

    assert opened_response.status_code == 200
    assert opened_response.json()["status"] == "OUVERTE"
    assert closed_response.status_code == 200
    assert closed_response.json()["status"] == "FERMEE"
    assert [(action, ident, user) for action, ident, user in calls] == [
        ("open", day_id, actor),
        ("close", day_id, actor),
    ]


def test_routes_propagate_app_error_details(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    _as_user(client, _user("SECRETARY"))
    day_id = uuid.uuid4()
    monkeypatch.setattr(
        service,
        "open_day",
        lambda *_a, **_k: (_ for _ in ()).throw(AppError(409, "DAY_ALREADY_OPEN")),
    )

    response = client.post(f"/consultation-days/{day_id}/open")
    assert response.status_code == 409
    assert response.json() == {"detail": "DAY_ALREADY_OPEN"}


def test_routes_validate_date_and_uuid_before_service(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    _as_user(client, _user("SECRETARY"))
    monkeypatch.setattr(
        service,
        "create_day",
        lambda *_a, **_k: pytest.fail("invalid date must be rejected first"),
    )
    monkeypatch.setattr(
        service,
        "open_day",
        lambda *_a, **_k: pytest.fail("invalid UUID must be rejected first"),
    )

    assert (
        client.post("/consultation-days", json={"date": "2026-02-30"}).status_code
        == 422
    )
    assert client.post("/consultation-days", json={}).status_code == 422
    assert client.post("/consultation-days/not-a-uuid/open").status_code == 422
