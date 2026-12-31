"""FastAPI application entry point."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import auth, bootstrap, consultation_days, health, tickets
from app.core.config import get_settings
from app.core.errors import register_error_handlers


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title="DZ-MedQueue API",
        version="0.1.0",
        docs_url="/docs",
        redoc_url=None,
    )

    # Bearer token in Authorization header: no cookies, so credentials are not needed.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    register_error_handlers(app)
    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(bootstrap.router)
    app.include_router(consultation_days.router)
    app.include_router(tickets.router)
    return app


app = create_app()
