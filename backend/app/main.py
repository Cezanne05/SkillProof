"""FastAPI application factory."""

import logging

from fastapi import FastAPI

from app.core.config import get_settings
from app.core.errors import register_exception_handlers
from app.core.middleware import RequestContextMiddleware
from app.modules.accounts.router import router as accounts_router
from app.modules.assessments.router import router as assessments_router
from app.modules.credentials.router import router as credentials_router
from app.modules.health.router import router as health_router
from app.modules.identity.router import router as identity_router
from app.modules.jobs.router import router as jobs_router
from app.modules.mentor.router import router as mentor_router
from app.modules.passport.router import router as passport_router
from app.modules.proofchain.router import router as proofchain_router
from app.modules.skillbarter.router import router as skillbarter_router

logging.basicConfig(level=logging.INFO, format="%(message)s")


def create_app() -> FastAPI:
    settings = get_settings()
    docs_url = f"{settings.api_prefix}/docs" if settings.is_development else None
    redoc_url = f"{settings.api_prefix}/redoc" if settings.is_development else None
    openapi_url = f"{settings.api_prefix}/openapi.json" if settings.is_development else None

    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        docs_url=docs_url,
        redoc_url=redoc_url,
        openapi_url=openapi_url,
    )

    app.add_middleware(RequestContextMiddleware)
    register_exception_handlers(app)

    app.include_router(health_router, prefix=settings.api_prefix)
    app.include_router(accounts_router, prefix=settings.api_prefix)
    app.include_router(identity_router, prefix=settings.api_prefix)
    app.include_router(proofchain_router, prefix=settings.api_prefix)
    app.include_router(assessments_router, prefix=settings.api_prefix)
    app.include_router(mentor_router, prefix=settings.api_prefix)
    app.include_router(credentials_router, prefix=settings.api_prefix)
    app.include_router(passport_router, prefix=settings.api_prefix)
    app.include_router(jobs_router, prefix=settings.api_prefix)
    app.include_router(skillbarter_router, prefix=settings.api_prefix)
    return app


app = create_app()
