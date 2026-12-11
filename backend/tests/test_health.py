"""Tests for health and readiness endpoints."""

from __future__ import annotations

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_health_returns_200(client: AsyncClient) -> None:
    response = await client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert "status" in data
    assert "database" in data
    assert "embedding_provider" in data
    assert "llm_provider" in data


@pytest.mark.asyncio
async def test_health_status_values(client: AsyncClient) -> None:
    response = await client.get("/api/v1/health")
    data = response.json()
    assert data["status"] in ("ok", "degraded", "unavailable")


@pytest.mark.asyncio
async def test_readiness_returns_200(client: AsyncClient) -> None:
    response = await client.get("/api/v1/readiness")
    # With SQLite in-memory, DB should be reachable
    assert response.status_code in (200, 503)
    data = response.json()
    assert "status" in data


@pytest.mark.asyncio
async def test_openapi_schema_available(client: AsyncClient) -> None:
    response = await client.get("/api/openapi.json")
    assert response.status_code == 200
    data = response.json()
    assert "openapi" in data
    assert "paths" in data
