"""Authentication schemas matching the frontend contract."""

from __future__ import annotations

import uuid
from typing import Annotated

from email_validator import EmailNotValidError, validate_email
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, field_validator
from pydantic.alias_generators import to_camel

from app.core.security import BCRYPT_MAX_PASSWORD_BYTES, TOKEN_TYPE

MIN_PASSWORD_LENGTH = 6


def _normalize_email(value: str) -> str:
    """Strip whitespace, lowercase, and validate RFC syntax without DNS lookup."""
    try:
        normalized = validate_email(
            value.strip(), check_deliverability=False
        ).normalized
    except (EmailNotValidError, AttributeError, TypeError) as exc:
        raise ValueError("Adresse email invalide") from exc
    return normalized.lower()


NormalizedEmail = Annotated[str, AfterValidator(_normalize_email)]


class CamelModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        from_attributes=True,
    )


class RegisterRequest(CamelModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: NormalizedEmail
    password: str = Field(min_length=MIN_PASSWORD_LENGTH)
    phone: str = Field(default="", max_length=32)

    @field_validator("full_name", "phone", mode="before")
    @classmethod
    def strip_text(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("password")
    @classmethod
    def password_fits_bcrypt(cls, value: str) -> str:
        if len(value.encode("utf-8")) > BCRYPT_MAX_PASSWORD_BYTES:
            raise ValueError(
                "Le mot de passe ne doit pas dépasser "
                f"{BCRYPT_MAX_PASSWORD_BYTES} octets"
            )
        return value


class LoginRequest(CamelModel):
    email: NormalizedEmail
    password: str


class UserPublic(CamelModel):
    id: uuid.UUID
    full_name: str
    email: str
    role: str
    patient_id: uuid.UUID | None = None
    doctor_id: uuid.UUID | None = None


class AuthResponse(BaseModel):
    """Token fields stay snake_case; nested user fields are camelCase."""

    access_token: str
    token_type: str = TOKEN_TYPE
    user: UserPublic


class MeResponse(BaseModel):
    user: UserPublic
