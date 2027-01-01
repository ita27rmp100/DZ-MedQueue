"""Ticket endpoints: thin HTTP layer over ticket_service."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.dependencies import CurrentUser, SessionDep, require_role
from app.models import User
from app.schemas.ticket import (
    TicketCreate,
    TicketCreateResponse,
    TicketDelayUpdate,
    TicketListResponse,
    TicketMutationResponse,
    TicketStatusUpdate,
)
from app.services import ticket_service

router = APIRouter(prefix="/tickets", tags=["tickets"])
StaffUser = Annotated[User, Depends(require_role("SECRETARY", "DOCTOR"))]


@router.get("", response_model=TicketListResponse)
def list_tickets(
    user: CurrentUser,
    session: SessionDep,
    day_id: uuid.UUID | None = None,
    status: str | None = None,
    search: str | None = None,
) -> TicketListResponse:
    return ticket_service.list_tickets(
        session, user, day_id=day_id, status=status, search=search
    )


@router.post("", response_model=TicketCreateResponse, status_code=201)
def create_ticket(
    user: CurrentUser, session: SessionDep, payload: TicketCreate
) -> TicketCreateResponse:
    return ticket_service.create_ticket(session, user, payload)


@router.patch("/{ticket_id}/status", response_model=TicketMutationResponse)
def transition_ticket(
    ticket_id: uuid.UUID,
    user: StaffUser,
    session: SessionDep,
    payload: TicketStatusUpdate,
) -> TicketMutationResponse:
    return ticket_service.transition_ticket(session, user, ticket_id, payload)


@router.patch("/{ticket_id}/delay", response_model=TicketMutationResponse)
def update_ticket_delay(
    ticket_id: uuid.UUID,
    user: StaffUser,
    session: SessionDep,
    payload: TicketDelayUpdate,
) -> TicketMutationResponse:
    return ticket_service.update_ticket_delay(session, user, ticket_id, payload)
