"""Authentication endpoints: thin HTTP layer over auth_service."""

from __future__ import annotations

from fastapi import APIRouter, status

from app.api.dependencies import CurrentUser, SessionDep
from app.schemas.auth import (
    AuthResponse,
    LoginRequest,
    MeResponse,
    RegisterRequest,
    UserPublic,
)
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(payload: RegisterRequest, session: SessionDep) -> AuthResponse:
    return auth_service.register(payload, session)


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, session: SessionDep) -> AuthResponse:
    return auth_service.authenticate(payload, session)


@router.get("/me", response_model=MeResponse)
def me(user: CurrentUser) -> MeResponse:
    return MeResponse(user=UserPublic.model_validate(user))
