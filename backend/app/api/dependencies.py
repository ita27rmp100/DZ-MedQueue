"""FastAPI dependencies: DB session, authenticated user, role authorization."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import AppError
from app.core.security import decode_access_token
from app.models import User
from app.repositories import user_repository

__all__ = ["get_db", "bearer_scheme", "get_current_user", "require_role"]

UNAUTHORIZED_DETAIL = "UNAUTHORIZED"
FORBIDDEN_DETAIL = "FORBIDDEN"

bearer_scheme = HTTPBearer(auto_error=False)

CredentialsDep = Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)]
SessionDep = Annotated[Session, Depends(get_db)]


def get_current_user(credentials: CredentialsDep, session: SessionDep) -> User:
    """Resolve the Bearer JWT to a live User; the role is read from the database."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AppError(401, UNAUTHORIZED_DETAIL)

    claims = decode_access_token(credentials.credentials)
    user = user_repository.get_by_id(session, claims.sub)
    if user is None or user.role != claims.role:
        raise AppError(401, UNAUTHORIZED_DETAIL)
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_role(*roles: str) -> Callable[..., User]:
    """Return a dependency that enforces roles from the database User."""
    allowed = frozenset(roles)

    def dependency(user: CurrentUser) -> User:
        if user.role not in allowed:
            raise AppError(403, FORBIDDEN_DETAIL)
        return user

    return dependency
