"""Health and readiness API endpoints."""

from typing import Literal

import httpx
from fastapi import APIRouter, Response
from pydantic import BaseModel

from app.core.config import get_settings
from app.core.db import check_db_connection
from app.infra.storage import LocalPrivateStorage

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    service: str = "skillproof-api"


class DependencyStatus(BaseModel):
    status: Literal["ok", "offline", "disabled", "error"]
    detail: str | None = None


class ReadyResponse(BaseModel):
    status: Literal["ready", "degraded"]
    database: DependencyStatus
    storage: DependencyStatus
    ollama: DependencyStatus


def check_ollama_status() -> DependencyStatus:
    settings = get_settings()
    if not settings.ollama_enabled:
        return DependencyStatus(status="disabled", detail="OLLAMA_ENABLED=false")
    try:
        resp = httpx.get(
            f"{settings.ollama_base_url.rstrip('/')}/api/tags",
            timeout=min(settings.ollama_timeout_seconds, 3.0),
        )
        if resp.status_code == 200:
            return DependencyStatus(status="ok", detail=settings.ollama_model)
        return DependencyStatus(status="offline", detail=f"HTTP {resp.status_code}")
    except Exception:
        return DependencyStatus(status="offline", detail="unreachable; manual review unaffected")


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse()


@router.get("/ready", response_model=ReadyResponse)
def ready(response: Response) -> ReadyResponse:
    settings = get_settings()
    db_ok, db_err = check_db_connection(settings.database_url)
    storage_ok, storage_err = LocalPrivateStorage(settings.private_storage_root).check_writable()
    ollama_status = check_ollama_status()

    db_status = DependencyStatus(status="ok" if db_ok else "error", detail=db_err)
    storage_status = DependencyStatus(status="ok" if storage_ok else "error", detail=storage_err)

    is_ready = db_ok and storage_ok
    if not is_ready:
        response.status_code = 503

    return ReadyResponse(
        status="ready" if is_ready else "degraded",
        database=db_status,
        storage=storage_status,
        ollama=ollama_status,
    )
