"""Semantic and keyword search endpoints."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.dependencies import DbDep, SettingsDep
from app.providers import get_embedding_provider
from app.repositories.document import ChunkRepository
from app.schemas.search import SearchRequest, SearchResponse, SearchResult
from app.services.embeddings import EmbeddingService, EmbeddingUnavailableError

router = APIRouter(prefix="/search", tags=["search"])


@router.post("", response_model=SearchResponse)
async def search(
    body: SearchRequest,
    db: DbDep,
    settings: SettingsDep,
) -> SearchResponse:
    chunk_repo = ChunkRepository(db)
    embedding_provider = get_embedding_provider(settings)
    embedding_service = EmbeddingService(embedding_provider)

    # Try semantic search first
    try:
        query_embedding = await embedding_service.embed_query(body.query)
        results = await chunk_repo.vector_search(
            query_embedding,
            top_k=body.limit,
            score_threshold=settings.retrieval_score_threshold,
        )
        search_type = "semantic"
        search_results = [
            SearchResult(
                document_id=r.chunk.document_id,
                document_name=r.document_name,
                excerpt=r.chunk.content[:400],
                page_number=r.chunk.page_number,
                chunk_index=r.chunk.chunk_index,
                score=round(r.score, 4),
                chunk_id=r.chunk.id,
            )
            for r in results
        ]
    except EmbeddingUnavailableError:
        # Fall back to keyword search
        results = await chunk_repo.keyword_search(body.query, top_k=body.limit)
        search_type = "keyword"
        search_results = [
            SearchResult(
                document_id=r.chunk.document_id,
                document_name=r.document_name,
                excerpt=r.chunk.content[:400],
                page_number=r.chunk.page_number,
                chunk_index=r.chunk.chunk_index,
                score=1.0,
                chunk_id=r.chunk.id,
            )
            for r in results
        ]

    return SearchResponse(
        results=search_results,
        query=body.query,
        search_type=search_type,
        total=len(search_results),
    )
