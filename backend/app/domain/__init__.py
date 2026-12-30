"""Pure domain rules: no database, no HTTP, no system clock."""

from app.domain.ticket_state_machine import (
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

__all__ = [
    "ALLOWED_TRANSITIONS",
    "ROLE_FOR_TARGET",
    "TIMESTAMP_FIELD_FOR_TARGET",
    "TICKET_STATUSES",
    "Actor",
    "TransitionPlan",
    "allowed_next_states",
    "assert_transition",
    "can_transition",
    "invalid_transition_detail",
    "is_active_status",
    "is_terminal_status",
    "plan_transition",
]
