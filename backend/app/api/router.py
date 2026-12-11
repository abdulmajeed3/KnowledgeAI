"""Top-level API router — mounts all route modules under /api/v1."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.routes import conversations, documents, health, search, settings, stats

api_router = APIRouter(prefix="/api/v1")

api_router.include_router(health.router)
api_router.include_router(stats.router)
api_router.include_router(documents.router)
api_router.include_router(conversations.router)
api_router.include_router(search.router)
api_router.include_router(settings.router)
