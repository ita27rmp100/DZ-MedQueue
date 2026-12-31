"""Bootstrap endpoint: thin HTTP layer over ticket_service."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.dependencies import CurrentUser, SessionDep
from app.schemas.ticket import BootstrapResponse
from app.services import ticket_service

router = APIRouter(prefix="/bootstrap", tags=["bootstrap"])


@router.get("", response_model=BootstrapResponse)
def get_bootstrap(user: CurrentUser, session: SessionDep) -> BootstrapResponse:
    return ticket_service.get_bootstrap(session, user)
