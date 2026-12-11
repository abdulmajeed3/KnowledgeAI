"""Pydantic schemas for settings endpoints."""

from __future__ import annotations

from pydantic import BaseModel


class ProviderStatus(BaseModel):
    name: str
    available: bool
    model: str
    error: str | None = None


class AppSettingsResponse(BaseModel):
    chunk_size: int
    chunk_overlap: int
    retrieval_top_k: int
    retrieval_score_threshold: float
    max_upload_size_mb: int
    allowed_extensions: list[str]
    embedding_provider: str
    embedding_model: str
    embedding_dimensions: int
    llm_provider: str
    llm_model: str
    llm_temperature: float
    llm_max_tokens: int
    max_question_length: int
    embedding_status: ProviderStatus
    llm_status: ProviderStatus
