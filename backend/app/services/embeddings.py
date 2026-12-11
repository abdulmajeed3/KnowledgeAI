"""Embedding service — wraps provider with batching and error handling."""

from __future__ import annotations

import logging

from app.providers.base import EmbeddingProvider
from app.services.chunking import Chunk

logger = logging.getLogger(__name__)

_BATCH_SIZE = 32


class EmbeddingUnavailableError(Exception):
    """Raised when the embedding provider cannot generate embeddings."""


class EmbeddingService:
    def __init__(self, provider: EmbeddingProvider) -> None:
        self._provider = provider

    @property
    def dimensions(self) -> int:
        return self._provider.dimensions

    async def embed_query(self, text: str) -> list[float]:
        """Embed a search query. Raises EmbeddingUnavailableError on failure."""
        available = await self._provider.is_available()
        if not available:
            raise EmbeddingUnavailableError(
                "Embedding provider is not available. "
                "Ensure Ollama is running and the embedding model is loaded, "
                "or configure an alternative provider."
            )
        try:
            return await self._provider.embed_text(text)
        except Exception as exc:
            logger.warning("Embedding query failed: %s", exc)
            raise EmbeddingUnavailableError(f"Embedding failed: {exc}") from exc

    async def embed_chunks(self, chunks: list[Chunk]) -> list[list[float] | None]:
        """
        Generate embeddings for a list of chunks.
        Returns a parallel list; individual entries may be None if the batch fails.
        If provider is unavailable, returns all-None list without raising.
        """
        available = await self._provider.is_available()
        if not available:
            logger.info("Embedding provider unavailable — storing chunks without embeddings.")
            return [None] * len(chunks)

        embeddings: list[list[float] | None] = []
        texts = [c.content for c in chunks]

        for batch_start in range(0, len(texts), _BATCH_SIZE):
            batch = texts[batch_start : batch_start + _BATCH_SIZE]
            try:
                batch_embeddings = await self._provider.embed_batch(batch)
                embeddings.extend(batch_embeddings)
            except Exception as exc:
                logger.warning(
                    "Embedding batch %d-%d failed: %s — storing nulls for this batch",
                    batch_start,
                    batch_start + len(batch),
                    exc,
                )
                embeddings.extend([None] * len(batch))

        return embeddings
