"""Pydantic schemas for health endpoints."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded", "unavailable"]
    database: bool
    embedding_provider: bool
    llm_provider: bool
    version: str = "0.1.0"
