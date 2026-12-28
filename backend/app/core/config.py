"""Application configuration loaded from environment variables / .env."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # The placeholder below is not a secret: production must override it via .env.
    # Step 3 will reject this default when running outside development.
    database_url: str = "postgresql://localhost/medqueue"
    jwt_secret: str = "change-me"
    frontend_url: str = "http://localhost:5173"
    access_token_expire_minutes: int = 60
    environment: str = "development"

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
