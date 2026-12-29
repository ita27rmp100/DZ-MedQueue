"""Application configuration loaded from environment variables / .env."""

from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parents[2] / ".env"

MIN_JWT_SECRET_LENGTH = 32
WEAK_JWT_SECRET_MARKERS = (
    "change-me",
    "changeme",
    "change_me",
    "replace-with",
    "replace_me",
    "your-secret",
    "placeholder",
    "generer",
    "generate-",
    "todo",
)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # No insecure default: JWT_SECRET must always be supplied by the environment.
    database_url: str = "postgresql://localhost/medqueue"
    jwt_secret: str
    frontend_url: str = "http://localhost:5173"
    access_token_expire_minutes: int = 60
    environment: str = "development"

    @field_validator("jwt_secret")
    @classmethod
    def validate_jwt_secret(cls, value: str) -> str:
        secret = value.strip()
        if len(secret) < MIN_JWT_SECRET_LENGTH:
            raise ValueError("JWT_SECRET must be at least 32 characters long")
        normalized = secret.lower()
        if (
            any(marker in normalized for marker in WEAK_JWT_SECRET_MARKERS)
            or "<" in secret
            or ">" in secret
        ):
            raise ValueError("JWT_SECRET must not be a placeholder")
        if len(set(secret)) < 4:
            raise ValueError("JWT_SECRET must not be a repetitive string")
        return secret

    @property
    def cors_origins(self) -> list[str]:
        return sorted(
            {
                self.frontend_url,
                "http://localhost:5173",
                "http://127.0.0.1:5173",
            }
        )


@lru_cache
def get_settings() -> Settings:
    """Return cached settings so .env is parsed once per process."""
    return Settings()
