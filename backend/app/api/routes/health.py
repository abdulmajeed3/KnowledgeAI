"""Health and readiness endpoints."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Response
from sqlalchemy import text

from app.api.dependencies import DbDep, SettingsDep
from app.providers import get_embedding_provider, get_llm_provider
from app.schemas.health import HealthResponse

logger = logging.getLogger(__name__)

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse, summary="Application health check")
async def health(db: DbDep, settings: SettingsDep) -> HealthResponse:
    """Returns connectivity status for the database and AI providers."""
    db_ok = False
    try:
        await db.execute(text("SELECT 1"))
        db_ok = True
    except Exception as exc:
        logger.warning("Database health check failed: %s", exc)

    embedding_ok = await get_embedding_provider(settings).is_available()
    llm_ok = await get_llm_provider(settings).is_available()

    if db_ok and embedding_ok and llm_ok:
        status = "ok"
    elif db_ok:
        status = "degraded"
    else:
        status = "unavailable"

    return HealthResponse(
        status=status,
        database=db_ok,
        embedding_provider=embedding_ok,
        llm_provider=llm_ok,
    )


@router.get("/readiness", summary="Readiness probe")
async def readiness(db: DbDep, response: Response) -> dict[str, str]:
    """Returns 200 when the database is reachable; 503 otherwise."""
    try:
        await db.execute(text("SELECT 1"))
        return {"status": "ready"}
    except Exception as exc:
        logger.warning("Readiness check failed: %s", exc)
        response.status_code = 503
        return {"status": "not ready", "detail": "Database unavailable"}
