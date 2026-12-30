"""Password hashing (bcrypt) and JWT creation/verification."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import bcrypt
import jwt

from app.core.config import get_settings
from app.core.errors import AppError

BCRYPT_ROUNDS = 12
BCRYPT_MAX_PASSWORD_BYTES = 72
ACCESS_TOKEN_ALGORITHM = "HS256"
TOKEN_TYPE = "bearer"
TOKEN_AUDIENCE_TYPE = "access"
VALID_ROLES = frozenset({"PATIENT", "SECRETARY", "DOCTOR"})

# Hash of an unknown random password, used when an email is not found at login
# so both failure paths pay the same bcrypt cost (no account enumeration by timing).
DUMMY_PASSWORD_HASH = "$2b$12$gD3ZmpQcmgBapxli9g9gruggPYoGAufTjh.lxD9wjfbTZ4phu91ta"


@dataclass(frozen=True)
class TokenClaims:
    sub: uuid.UUID
    role: str


def hash_password(password: str) -> str:
    """Hash *password* with bcrypt and a fresh per-password salt."""
    raw = password.encode("utf-8")
    if len(raw) > BCRYPT_MAX_PASSWORD_BYTES:
        raise ValueError("Password must not exceed 72 UTF-8 bytes")
    return bcrypt.hashpw(raw, bcrypt.gensalt(rounds=BCRYPT_ROUNDS)).decode("ascii")


def verify_password(password: str, password_hash: str) -> bool:
    """Constant-time bcrypt check; malformed or oversized inputs return False."""
    raw = password.encode("utf-8")
    if len(raw) > BCRYPT_MAX_PASSWORD_BYTES:
        return False
    try:
        return bcrypt.checkpw(raw, password_hash.encode("ascii"))
    except (ValueError, UnicodeEncodeError):
        return False


def verify_dummy_password(password: str) -> bool:
    """Spend a bcrypt comparison for an unknown email at login."""
    return verify_password(password, DUMMY_PASSWORD_HASH)


def create_access_token(
    user_id: uuid.UUID,
    role: str,
    *,
    expires_minutes: int | None = None,
    now: datetime | None = None,
) -> str:
    """Sign a short-lived HS256 access token with Settings.jwt_secret."""
    settings = get_settings()
    minutes = (
        settings.access_token_expire_minutes
        if expires_minutes is None
        else expires_minutes
    )
    issued_at = now if now is not None else datetime.now(UTC)
    if issued_at.tzinfo is None:
        issued_at = issued_at.replace(tzinfo=UTC)

    payload = {
        "sub": str(user_id),
        "role": role,
        "typ": TOKEN_AUDIENCE_TYPE,
        "iat": int(issued_at.timestamp()),
        "exp": int((issued_at + timedelta(minutes=minutes)).timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=ACCESS_TOKEN_ALGORITHM)


def decode_access_token(token: str) -> TokenClaims:
    """Validate signature, expiration and required claims, or raise 401."""
    try:
        payload = jwt.decode(
            token,
            get_settings().jwt_secret,
            algorithms=[ACCESS_TOKEN_ALGORITHM],
            options={"require": ["sub", "role", "typ", "iat", "exp"]},
        )
        if payload["typ"] != TOKEN_AUDIENCE_TYPE:
            raise AppError(401, "UNAUTHORIZED")
        role = payload["role"]
        if role not in VALID_ROLES:
            raise AppError(401, "UNAUTHORIZED")
        return TokenClaims(sub=uuid.UUID(str(payload["sub"])), role=role)
    except (jwt.PyJWTError, ValueError, TypeError, KeyError) as exc:
        raise AppError(401, "UNAUTHORIZED") from exc
