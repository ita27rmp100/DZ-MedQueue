"""Shared pytest setup: ephemeral JWT secret and DB-free config for unit tests."""

import os
import secrets

from app.core.config import get_settings

# Imported before test modules, so app.main -> get_settings() sees these values.
# Fake URLs are never connected to; no secret is hardcoded in the codebase.
DEV_DSN = "postgresql+psycopg://test:test@localhost:5432/medqueue_dev"
TEST_DSN = "postgresql+psycopg://test:test@localhost:5432/medqueue_test"
os.environ["JWT_SECRET"] = secrets.token_urlsafe(32)
os.environ["DATABASE_URL"] = DEV_DSN
os.environ["TEST_DATABASE_URL"] = TEST_DSN
get_settings.cache_clear()
