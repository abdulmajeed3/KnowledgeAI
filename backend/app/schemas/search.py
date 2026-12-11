"""Pydantic schemas for search endpoints."""

from __future__ import annotations

import uuid
from typing import Literal

from pydantic import BaseModel, Field


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=500)
    limit: int = Field(default=10, ge=1, le=50)


class SearchResult(BaseModel):
    document_id: uuid.UUID
    document_name: str
    excerpt: str
    page_number: int | None = None
    chunk_index: int
    score: float
    chunk_id: uuid.UUID


class SearchResponse(BaseModel):
    results: list[SearchResult]
    query: str
    search_type: Literal["semantic", "keyword"]
    total: int
