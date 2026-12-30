"""Application configuration loaded from environment variables / .env."""

from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

from pydantic import Field, ValidationInfo, field_validator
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
POSTGRESQL_PREFIX = "postgresql://"
PSYCOPG_PREFIX = "postgresql+psycopg://"


def _database_identity(url: str) -> tuple[str, int | None, str]:
    """Identify a database by (host, port, name), ignoring credentials."""
    parsed = urlsplit(url)
    database_name = parsed.path.rsplit("/", 1)[-1]
    return (parsed.hostname or "", parsed.port, database_name)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # DATABASE_URL is required; TEST_DATABASE_URL is optional (absent in production
    # on Render) and, when provided, must target a distinct database.
    database_url: str
    test_database_url: str | None = None
    jwt_secret: str
    frontend_url: str = "http://localhost:5173"
    access_token_expire_minutes: int = Field(default=60, ge=1, le=1440)
    environment: str = "development"

    @field_validator("test_database_url", mode="before")
    @classmethod
    def empty_test_database_url_is_unset(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("database_url", "test_database_url")
    @classmethod
    def normalize_postgres_dsn(cls, value: str | None) -> str | None:
        if value is None:
            return None
        url = value.strip()
        if url.startswith(POSTGRESQL_PREFIX):
            return PSYCOPG_PREFIX + url[len(POSTGRESQL_PREFIX) :]
        if not url.startswith(PSYCOPG_PREFIX):
            raise ValueError(
                "Database URLs must be postgresql:// URLs using the psycopg 3 driver"
            )
        return url

    @field_validator("test_database_url")
    @classmethod
    def validate_distinct_test_database(
        cls, value: str | None, info: ValidationInfo
    ) -> str | None:
        if value is None:
            return None
        database_url = info.data.get("database_url")
        if database_url and (
            value == database_url
            or _database_identity(value) == _database_identity(database_url)
        ):
            raise ValueError(
                "TEST_DATABASE_URL must target a different database than DATABASE_URL"
            )
        return value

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
