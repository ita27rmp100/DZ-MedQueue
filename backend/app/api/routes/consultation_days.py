"""Consultation day endpoints: thin HTTP layer over consultation_day_service."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.api.dependencies import CurrentUser, SessionDep, require_role
from app.models import User
from app.schemas.consultation_day import DayCreate, DayPublic
from app.services import consultation_day_service

router = APIRouter(prefix="/consultation-days", tags=["consultation-days"])
SecretaryUser = Annotated[User, Depends(require_role("SECRETARY"))]


@router.get("", response_model=list[DayPublic])
def list_days(user: CurrentUser, session: SessionDep) -> list[DayPublic]:
    return consultation_day_service.list_days(session, user)


@router.post("", response_model=DayPublic, status_code=status.HTTP_201_CREATED)
def create_day(
    payload: DayCreate, user: SecretaryUser, session: SessionDep
) -> DayPublic:
    return consultation_day_service.create_day(payload, session, user)


@router.post("/{day_id}/open", response_model=DayPublic)
def open_day(day_id: uuid.UUID, user: SecretaryUser, session: SessionDep) -> DayPublic:
    return consultation_day_service.open_day(day_id, session, user)


@router.post("/{day_id}/close", response_model=DayPublic)
def close_day(day_id: uuid.UUID, user: SecretaryUser, session: SessionDep) -> DayPublic:
    return consultation_day_service.close_day(day_id, session, user)
