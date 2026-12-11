"""Application settings endpoint."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.dependencies import SettingsDep
from app.providers import get_embedding_provider, get_llm_provider
from app.schemas.settings import AppSettingsResponse, ProviderStatus

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("", response_model=AppSettingsResponse)
async def get_settings_view(settings: SettingsDep) -> AppSettingsResponse:
    embedding_provider = get_embedding_provider(settings)
    llm_provider = get_llm_provider(settings)

    embedding_available = await embedding_provider.is_available()
    llm_available = await llm_provider.is_available()

    embedding_status = ProviderStatus(
        name=settings.embedding_provider,
        available=embedding_available,
        model=settings.embedding_model,
        error=None if embedding_available else "Provider not reachable or model not loaded",
    )
    llm_status = ProviderStatus(
        name=settings.llm_provider,
        available=llm_available,
        model=settings.llm_model,
        error=None if llm_available else "Provider not reachable or model not loaded",
    )

    return AppSettingsResponse(
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
        retrieval_top_k=settings.retrieval_top_k,
        retrieval_score_threshold=settings.retrieval_score_threshold,
        max_upload_size_mb=settings.max_upload_size_mb,
        allowed_extensions=settings.allowed_extensions,
        embedding_provider=settings.embedding_provider,
        embedding_model=settings.embedding_model,
        embedding_dimensions=settings.active_embedding_dimensions,
        llm_provider=settings.llm_provider,
        llm_model=settings.llm_model,
        llm_temperature=settings.llm_temperature,
        llm_max_tokens=settings.llm_max_tokens,
        max_question_length=settings.api_max_question_length,
        embedding_status=embedding_status,
        llm_status=llm_status,
    )
