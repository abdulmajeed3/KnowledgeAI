"""FastAPI dependency factories."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.providers import get_embedding_provider, get_llm_provider
from app.services.conversations import ConversationService
from app.services.documents import DocumentService
from app.services.embeddings import EmbeddingService
from app.services.generation import GenerationService
from app.services.retrieval import RetrievalService


def get_document_service(
    settings: Annotated[Settings, Depends(get_settings)],
) -> DocumentService:
    embedding_provider = get_embedding_provider(settings)
    embedding_service = EmbeddingService(embedding_provider)
    return DocumentService(settings=settings, embedding_service=embedding_service)


def get_conversation_service(
    settings: Annotated[Settings, Depends(get_settings)],
) -> ConversationService:
    embedding_provider = get_embedding_provider(settings)
    embedding_service = EmbeddingService(embedding_provider)
    llm_provider = get_llm_provider(settings)
    retrieval_service = RetrievalService(
        embedding_service=embedding_service,
        top_k=settings.retrieval_top_k,
        score_threshold=settings.retrieval_score_threshold,
    )
    generation_service = GenerationService(llm_provider=llm_provider)
    return ConversationService(
        settings=settings,
        retrieval_service=retrieval_service,
        generation_service=generation_service,
    )


class PaginationParams:
    def __init__(
        self,
        page: int = Query(default=1, ge=1, description="Page number"),
        page_size: int = Query(default=20, ge=1, le=100, description="Items per page"),
    ) -> None:
        self.page = page
        self.page_size = page_size


DbDep = Annotated[AsyncSession, Depends(get_db)]
SettingsDep = Annotated[Settings, Depends(get_settings)]
DocServiceDep = Annotated[DocumentService, Depends(get_document_service)]
ConvServiceDep = Annotated[ConversationService, Depends(get_conversation_service)]
PaginationDep = Annotated[PaginationParams, Depends()]
