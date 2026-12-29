"""Shared pytest setup: ephemeral JWT secret generated for the test session."""

import os
import secrets

from app.core.config import get_settings

# Imported before test modules, so app.main -> get_settings() sees this value.
# Nothing is written to disk and no secret is hardcoded in the codebase.
os.environ["JWT_SECRET"] = secrets.token_urlsafe(32)
get_settings.cache_clear()
