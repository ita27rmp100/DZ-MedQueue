"""Unit tests for the pure ticket state machine (no database, no HTTP)."""

from __future__ import annotations

import re
from dataclasses import FrozenInstanceError
from datetime import UTC, datetime
from itertools import product
from pathlib import Path
from uuid import uuid4

import pytest

from app.core.errors import AppError
from app.domain import (
    ALLOWED_TRANSITIONS,
    ROLE_FOR_TARGET,
    TICKET_STATUSES,
    TIMESTAMP_FIELD_FOR_TARGET,
    Actor,
    TransitionPlan,
    allowed_next_states,
    assert_transition,
    can_transition,
    invalid_transition_detail,
    is_active_status,
    is_terminal_status,
    plan_transition,
)
from app.models import Ticket

ROOT = Path(__file__).resolve().parents[3]

# Literal mirror of frontend/src/utils/ticketStateMachine.js (independent oracle).
FRONTEND_ALLOWED_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "EN_ATTENTE": ("APPELE", "ABSENT"),
    "APPELE": ("EN_CONSULTATION", "ABSENT"),
    "EN_CONSULTATION": ("TERMINE",),
    "TERMINE": (),
    "ABSENT": (),
}
FRONTEND_ROLE_FOR_TARGET = {
    "APPELE": "SECRETARY",
    "ABSENT": "SECRETARY",
    "EN_CONSULTATION": "DOCTOR",
    "TERMINE": "DOCTOR",
}
FRONTEND_TIMESTAMP_FOR_TARGET = {
    "APPELE": "called_at",
    "ABSENT": "absence_marked_at",
    "EN_CONSULTATION": "consultation_started_at",
    "TERMINE": "completed_at",
}

DOCTOR_ID = uuid4()
OTHER_DOCTOR_ID = uuid4()
AT = datetime(2026, 12, 30, 9, 15, tzinfo=UTC)

ACTORS: dict[str, Actor] = {
    "SECRETARY": Actor(role="SECRETARY", user_id=uuid4()),
    "DOCTOR_OWNER": Actor(role="DOCTOR", doctor_id=DOCTOR_ID, user_id=uuid4()),
    "DOCTOR_OTHER": Actor(role="DOCTOR", doctor_id=OTHER_DOCTOR_ID, user_id=uuid4()),
    "PATIENT": Actor(role="PATIENT", user_id=uuid4()),
}


def _camel(snake: str) -> str:
    head, *tail = snake.split("_")
    return head + "".join(part.capitalize() for part in tail)


def test_constants_match_frontend_literal_and_model_columns() -> None:
    assert TICKET_STATUSES == (
        "EN_ATTENTE",
        "APPELE",
        "EN_CONSULTATION",
        "TERMINE",
        "ABSENT",
    )
    assert ALLOWED_TRANSITIONS == FRONTEND_ALLOWED_TRANSITIONS
    assert ROLE_FOR_TARGET == FRONTEND_ROLE_FOR_TARGET
    assert TIMESTAMP_FIELD_FOR_TARGET == FRONTEND_TIMESTAMP_FOR_TARGET
    assert set(TIMESTAMP_FIELD_FOR_TARGET.values()) <= set(
        Ticket.__table__.columns.keys()
    )
    assert "created_at" not in TIMESTAMP_FIELD_FOR_TARGET.values()


def test_constants_match_frontend_js_sources() -> None:
    machine_js = (
        ROOT / "frontend" / "src" / "utils" / "ticketStateMachine.js"
    ).read_text(encoding="utf-8")
    block = machine_js.split("export const ALLOWED_TRANSITIONS = {", 1)[1].split(
        "\n};", 1
    )[0]
    entries = re.findall(r"\[TICKET_STATUS\.(\w+)\]:\s*\[([^\]]*)\]", block)
    parsed = {
        status: tuple(re.findall(r"TICKET_STATUS\.(\w+)", items))
        for status, items in entries
    }
    assert parsed == FRONTEND_ALLOWED_TRANSITIONS

    mock_js = (ROOT / "frontend" / "src" / "mocks" / "mockBackend.js").read_text(
        encoding="utf-8"
    )
    secretary_actions = set(
        re.findall(
            r"TICKET_STATUS\.(\w+)",
            re.search(r"const secretaryActions = \[([^\]]+)\]", mock_js).group(1),  # type: ignore[union-attr]
        )
    )
    doctor_actions = set(
        re.findall(
            r"TICKET_STATUS\.(\w+)",
            re.search(r"const doctorActions = \[([^\]]+)\]", mock_js).group(1),  # type: ignore[union-attr]
        )
    )
    assert {
        target for target, role in ROLE_FOR_TARGET.items() if role == "SECRETARY"
    } == secretary_actions
    assert {
        target for target, role in ROLE_FOR_TARGET.items() if role == "DOCTOR"
    } == doctor_actions
    assert {_camel(field) for field in TIMESTAMP_FIELD_FOR_TARGET.values()} == set(
        re.findall(r"ticket\.(\w+) = nowIso;", mock_js)
    )


@pytest.mark.parametrize(
    "status",
    [
        *TICKET_STATUSES,
        "INCONNU",
        "",
    ],
)
def test_allowed_next_states_and_predicates_are_fail_closed(status: str) -> None:
    expected = FRONTEND_ALLOWED_TRANSITIONS.get(status, ())
    assert allowed_next_states(status) == expected
    assert can_transition(status, "APPELE") == ("APPELE" in expected)
    assert is_terminal_status(status) == (len(expected) == 0)
    assert is_active_status(status) == (
        status in {"EN_ATTENTE", "APPELE", "EN_CONSULTATION"}
    )


def test_invalid_transition_detail_is_lowercase_and_informative() -> None:
    detail = invalid_transition_detail("EN_ATTENTE", "TERMINE")
    assert isinstance(detail, str)
    assert "transition" in detail
    assert "transition" in detail and "Transition" not in detail
    assert "EN_ATTENTE" in detail and "TERMINE" in detail
    assert "APPELE" in detail and "ABSENT" in detail

    terminal_detail = invalid_transition_detail("TERMINE", "APPELE")
    assert "transition" in terminal_detail
    assert "aucun" in terminal_detail


def test_assert_transition_returns_target_or_409() -> None:
    assert assert_transition("EN_ATTENTE", "APPELE") == "APPELE"
    with pytest.raises(AppError) as exc_info:
        assert_transition("ABSENT", "EN_ATTENTE")
    assert exc_info.value.status_code == 409
    assert isinstance(exc_info.value.detail, str)
    assert "transition" in exc_info.value.detail
    assert "transition" in exc_info.value.detail
    assert "Transition" not in exc_info.value.detail


@pytest.mark.parametrize(
    ("current", "target"), list(product(TICKET_STATUSES, repeat=2))
)
@pytest.mark.parametrize("actor_name", list(ACTORS))
def test_all_25_status_pairs_times_all_4_actors(
    current: str, target: str, actor_name: str
) -> None:
    """Exhaustive matrix: 100 cases, transition 409 before authorization 403."""
    actor = ACTORS[actor_name]
    allowed = target in FRONTEND_ALLOWED_TRANSITIONS[current]

    if not allowed:
        with pytest.raises(AppError) as exc_info:
            plan_transition(current, target, actor, ticket_doctor_id=DOCTOR_ID, at=AT)
        assert exc_info.value.status_code == 409
        assert isinstance(exc_info.value.detail, str)
        assert "transition" in exc_info.value.detail
        assert "Transition" not in exc_info.value.detail
        return

    expected_role = FRONTEND_ROLE_FOR_TARGET[target]
    unauthorized = actor.role != expected_role or (
        expected_role == "DOCTOR" and actor.doctor_id != DOCTOR_ID
    )
    if unauthorized:
        with pytest.raises(AppError) as exc_info:
            plan_transition(current, target, actor, ticket_doctor_id=DOCTOR_ID, at=AT)
        assert exc_info.value.status_code == 403
        assert exc_info.value.detail == "FORBIDDEN"
        return

    plan = plan_transition(current, target, actor, ticket_doctor_id=DOCTOR_ID, at=AT)
    assert plan == TransitionPlan(
        target_status=target,
        timestamp_field=FRONTEND_TIMESTAMP_FOR_TARGET[target],
        timestamp_at=AT,
    )


@pytest.mark.parametrize(
    ("current", "target"), list(product(["INCONNU", ""], TICKET_STATUSES))
)
def test_unknown_current_status_is_409_transition(current: str, target: str) -> None:
    for actor in ACTORS.values():
        with pytest.raises(AppError) as exc_info:
            plan_transition(current, target, actor, ticket_doctor_id=DOCTOR_ID, at=AT)
        assert exc_info.value.status_code == 409
        assert "transition" in exc_info.value.detail


@pytest.mark.parametrize("target", ["INCONNU", ""])
def test_unknown_target_status_is_409_transition(target: str) -> None:
    for actor in ACTORS.values():
        for current in TICKET_STATUSES:
            with pytest.raises(AppError) as exc_info:
                plan_transition(
                    current, target, actor, ticket_doctor_id=DOCTOR_ID, at=AT
                )
            assert exc_info.value.status_code == 409
            assert "transition" in exc_info.value.detail


@pytest.mark.parametrize(
    ("current", "target"),
    [("APPELE", "EN_CONSULTATION"), ("EN_CONSULTATION", "TERMINE")],
)
def test_doctor_missing_fk_fails_closed(current: str, target: str) -> None:
    owner = ACTORS["DOCTOR_OWNER"]
    for actor, ticket_doctor_id in (
        (Actor("DOCTOR", doctor_id=None), DOCTOR_ID),
        (owner, None),
        (Actor("DOCTOR", doctor_id=None), None),
    ):
        with pytest.raises(AppError) as exc_info:
            plan_transition(
                current, target, actor, ticket_doctor_id=ticket_doctor_id, at=AT
            )
        assert exc_info.value.status_code == 403
        assert exc_info.value.detail == "FORBIDDEN"


def test_plan_is_pure_frozen_and_does_not_reuse_the_system_clock() -> None:
    actor = ACTORS["SECRETARY"]
    other_at = datetime(2027, 1, 2, 10, 0, tzinfo=UTC)
    first = plan_transition("EN_ATTENTE", "APPELE", actor, ticket_doctor_id=None, at=AT)
    second = plan_transition(
        "EN_ATTENTE", "APPELE", actor, ticket_doctor_id=None, at=other_at
    )
    assert first.timestamp_at is AT
    assert second.timestamp_at is other_at
    assert first != second
    assert actor == ACTORS["SECRETARY"]

    with pytest.raises(FrozenInstanceError):
        first.timestamp_at = other_at  # type: ignore[misc]
    with pytest.raises(FrozenInstanceError):
        actor.role = "DOCTOR"  # type: ignore[misc]


def test_timestamp_field_is_exactly_one_per_reachable_target() -> None:
    assert set(TIMESTAMP_FIELD_FOR_TARGET) == set(FRONTEND_ROLE_FOR_TARGET)
    for target, field in TIMESTAMP_FIELD_FOR_TARGET.items():
        current = next(
            src for src, targets in ALLOWED_TRANSITIONS.items() if target in targets
        )
        role = "SECRETARY" if ROLE_FOR_TARGET[target] == "SECRETARY" else "DOCTOR"
        actor = Actor(role=role, doctor_id=DOCTOR_ID)
        plan = plan_transition(
            current, target, actor, ticket_doctor_id=DOCTOR_ID, at=AT
        )
        assert plan.timestamp_field == field
        assert isinstance(plan.timestamp_at, datetime)
        assert plan.timestamp_at.tzinfo == UTC
