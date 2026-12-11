"""Retrieval service — vector and keyword search over document chunks."""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.document import ChunkRepository
from app.services.embeddings import EmbeddingService, EmbeddingUnavailableError

logger = logging.getLogger(__name__)


@dataclass
class RetrievedChunk:
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    document_name: str
    content: str
    page_number: int | None
    chunk_index: int
    score: float
    search_type: str  # "semantic" or "keyword"


class RetrievalService:
    def __init__(
        self,
        embedding_service: EmbeddingService,
        top_k: int = 5,
        score_threshold: float = 0.3,
    ) -> None:
        self._embedding_service = embedding_service
        self._top_k = top_k
        self._score_threshold = score_threshold

    async def retrieve(
        self,
        query: str,
        db: AsyncSession,
    ) -> tuple[list[RetrievedChunk], str]:
        """
        Retrieve relevant chunks for a query.
        Returns (chunks, search_type) where search_type is "semantic" or "keyword".
        Falls back to keyword search when embeddings are unavailable.
        """
        chunk_repo = ChunkRepository(db)

        # Attempt semantic search
        try:
            query_embedding = await self._embedding_service.embed_query(query)
            results = await chunk_repo.vector_search(
                query_embedding,
                top_k=self._top_k,
                score_threshold=self._score_threshold,
            )
            if results:
                retrieved = [
                    RetrievedChunk(
                        chunk_id=r.chunk.id,
                        document_id=r.chunk.document_id,
                        document_name=r.document_name,
                        content=r.chunk.content,
                        page_number=r.chunk.page_number,
                        chunk_index=r.chunk.chunk_index,
                        score=r.score,
                        search_type="semantic",
                    )
                    for r in results
                ]
                retrieved.sort(key=lambda c: c.score, reverse=True)
                return retrieved, "semantic"
            # No results above threshold — still counts as semantic search
            return [], "semantic"

        except EmbeddingUnavailableError:
            logger.info("Embedding unavailable — falling back to keyword search")

        # Keyword fallback
        results = await chunk_repo.keyword_search(query, top_k=self._top_k)
        retrieved = [
            RetrievedChunk(
                chunk_id=r.chunk.id,
                document_id=r.chunk.document_id,
                document_name=r.document_name,
                content=r.chunk.content,
                page_number=r.chunk.page_number,
                chunk_index=r.chunk.chunk_index,
                score=r.score,
                search_type="keyword",
            )
            for r in results
        ]
        return retrieved, "keyword"
