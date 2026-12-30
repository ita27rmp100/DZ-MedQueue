"""Registration and login business logic; owns the transaction boundary."""

from __future__ import annotations

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.security import (
    create_access_token,
    hash_password,
    verify_dummy_password,
    verify_password,
)
from app.models import Patient, User
from app.repositories import patient_repository, user_repository
from app.schemas.auth import AuthResponse, LoginRequest, RegisterRequest, UserPublic

EMAIL_CONFLICT_CONSTRAINT = "uq_users_email_lower"
UNAUTHORIZED_DETAIL = "UNAUTHORIZED"
EMAIL_ALREADY_EXISTS_DETAIL = "EMAIL_ALREADY_EXISTS"


def _build_auth_response(user: User) -> AuthResponse:
    return AuthResponse(
        access_token=create_access_token(user.id, user.role),
        user=UserPublic.model_validate(user),
    )


def _is_email_conflict(exc: IntegrityError) -> bool:
    """Only the unique email index maps to 409; other violations propagate."""
    diag = getattr(exc.orig, "diag", None)
    constraint = getattr(diag, "constraint_name", None)
    if isinstance(constraint, str):
        return constraint == EMAIL_CONFLICT_CONSTRAINT
    return EMAIL_CONFLICT_CONSTRAINT in str(exc.orig)


def register(payload: RegisterRequest, session: Session) -> AuthResponse:
    """Create a Patient and its PATIENT User atomically; return a signed token."""
    email = payload.email.strip().lower()
    if user_repository.get_by_email_lower(session, email) is not None:
        raise AppError(409, EMAIL_ALREADY_EXISTS_DETAIL)

    password_hash = hash_password(payload.password)
    patient = Patient(full_name=payload.full_name, phone=payload.phone)
    user = User(
        full_name=payload.full_name,
        email=email,
        password_hash=password_hash,
        role="PATIENT",
        patient=patient,
    )

    try:
        patient_repository.add(session, patient)
        user_repository.add(session, user)
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        if _is_email_conflict(exc):
            raise AppError(409, EMAIL_ALREADY_EXISTS_DETAIL) from exc
        raise
    except Exception:
        session.rollback()
        raise

    return _build_auth_response(user)


def authenticate(payload: LoginRequest, session: Session) -> AuthResponse:
    """Verify credentials with an identical 401 for unknown email and bad password."""
    email = payload.email.strip().lower()
    user = user_repository.get_by_email_lower(session, email)
    if user is None:
        # Pay the same bcrypt cost as a real account to avoid timing enumeration.
        verify_dummy_password(payload.password)
        raise AppError(401, UNAUTHORIZED_DETAIL)
    if not verify_password(payload.password, user.password_hash):
        raise AppError(401, UNAUTHORIZED_DETAIL)
    return _build_auth_response(user)
