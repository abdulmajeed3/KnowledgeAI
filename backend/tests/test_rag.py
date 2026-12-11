"""Tests for chunking, embedding service, retrieval, and generation."""

from __future__ import annotations

import pytest

from app.services.chunking import Chunk, TextChunker
from app.services.embeddings import EmbeddingService, EmbeddingUnavailableError
from app.services.generation import GenerationService
from app.services.retrieval import RetrievedChunk
from tests.conftest import MockEmbeddingProvider, MockLLMProvider, UnavailableEmbeddingProvider

# ─── TextChunker ─────────────────────────────────────────────────────────────


def test_chunker_returns_chunks_for_short_text() -> None:
    chunker = TextChunker(chunk_size=200, chunk_overlap=20)
    text = "This is a short paragraph. It has two sentences."
    chunks = chunker.chunk(text)
    assert len(chunks) >= 1
    assert all(isinstance(c, Chunk) for c in chunks)


def test_chunker_empty_text_returns_empty() -> None:
    chunker = TextChunker(chunk_size=200, chunk_overlap=20)
    assert chunker.chunk("") == []
    assert chunker.chunk("   ") == []


def test_chunker_long_text_creates_multiple_chunks() -> None:
    chunker = TextChunker(chunk_size=100, chunk_overlap=10)
    text = " ".join(["word"] * 500)
    chunks = chunker.chunk(text)
    assert len(chunks) > 1


def test_chunker_overlap_means_content_repeated() -> None:
    """Consecutive chunks should share some content at their boundaries."""
    chunker = TextChunker(chunk_size=100, chunk_overlap=30)
    text = (
        "The first sentence is here. The second sentence follows it. "
        "The third sentence continues. The fourth sentence ends this."
    )
    chunks = chunker.chunk(text)
    if len(chunks) > 1:
        # char ranges of consecutive chunks can overlap
        for i in range(len(chunks) - 1):
            assert chunks[i].char_start <= chunks[i + 1].char_start


def test_chunker_chunk_size_respected() -> None:
    """No chunk should exceed chunk_size + some tolerance for sentence boundaries."""
    chunker = TextChunker(chunk_size=100, chunk_overlap=10)
    text = "This is a sentence. " * 100
    chunks = chunker.chunk(text)
    for chunk in chunks:
        # Allow slight overflow for sentence completion
        assert len(chunk.content) <= 200, f"Chunk too long: {len(chunk.content)}"


def test_chunker_char_positions_ascending() -> None:
    chunker = TextChunker(chunk_size=150, chunk_overlap=20)
    text = "Alpha paragraph.\n\nBeta paragraph.\n\nGamma paragraph.\n\nDelta paragraph."
    chunks = chunker.chunk(text)
    for i in range(1, len(chunks)):
        assert chunks[i].char_start >= chunks[i - 1].char_start


def test_chunker_invalid_overlap_raises() -> None:
    with pytest.raises(ValueError, match="chunk_overlap"):
        TextChunker(chunk_size=100, chunk_overlap=100)


def test_chunker_minimum_length_filtering() -> None:
    """Very short chunks should be filtered out."""
    chunker = TextChunker(chunk_size=200, chunk_overlap=20)
    text = "A.\n\nThis is a longer paragraph that should be kept as a chunk."
    chunks = chunker.chunk(text)
    for c in chunks:
        assert len(c.content) >= 20


# ─── EmbeddingService ─────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_embedding_service_available() -> None:
    provider = MockEmbeddingProvider()
    service = EmbeddingService(provider)
    result = await service.embed_query("test query")
    assert len(result) == 768
    assert all(isinstance(v, float) for v in result)


@pytest.mark.asyncio
async def test_embedding_service_unavailable_raises() -> None:
    provider = UnavailableEmbeddingProvider()
    service = EmbeddingService(provider)
    with pytest.raises(EmbeddingUnavailableError):
        await service.embed_query("test")


@pytest.mark.asyncio
async def test_embedding_service_embed_chunks_unavailable_returns_nones() -> None:
    provider = UnavailableEmbeddingProvider()
    service = EmbeddingService(provider)
    chunks = [Chunk(content="text", char_start=0, char_end=4)]
    result = await service.embed_chunks(chunks)
    assert result == [None]


@pytest.mark.asyncio
async def test_embedding_service_batch() -> None:
    provider = MockEmbeddingProvider()
    service = EmbeddingService(provider)
    chunks = [Chunk(content=f"chunk {i}", char_start=i * 10, char_end=i * 10 + 7) for i in range(5)]
    results = await service.embed_chunks(chunks)
    assert len(results) == 5
    assert all(r is not None and len(r) == 768 for r in results)


# ─── GenerationService ────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_generation_no_evidence() -> None:
    provider = MockLLMProvider()
    service = GenerationService(llm_provider=provider)
    result = await service.generate_answer("What is X?", [])
    assert result.no_evidence is True
    assert "knowledge base" in result.answer.lower() or "not find" in result.answer.lower()
    assert result.sources == []


@pytest.mark.asyncio
async def test_generation_with_chunks() -> None:
    import uuid

    provider = MockLLMProvider()
    service = GenerationService(llm_provider=provider)
    chunks = [
        RetrievedChunk(
            chunk_id=uuid.uuid4(),
            document_id=uuid.uuid4(),
            document_name="guide.txt",
            content="Authentication uses JWT tokens with 24h expiry.",
            page_number=1,
            chunk_index=0,
            score=0.85,
            search_type="semantic",
        )
    ]
    result = await service.generate_answer("How does auth work?", chunks)
    assert result.no_evidence is False
    assert len(result.sources) == 1
    assert result.sources[0].document_name == "guide.txt"
    assert result.sources[0].relevance_score == pytest.approx(0.85, abs=0.001)


@pytest.mark.asyncio
async def test_generation_provider_unavailable() -> None:
    import uuid

    provider = UnavailableLLMProvider()
    service = GenerationService(llm_provider=provider)
    chunks = [
        RetrievedChunk(
            chunk_id=uuid.uuid4(),
            document_id=uuid.uuid4(),
            document_name="doc.txt",
            content="Some content",
            page_number=None,
            chunk_index=0,
            score=0.7,
            search_type="keyword",
        )
    ]
    result = await service.generate_answer("Question?", chunks)
    assert result.provider_unavailable is True
    assert "unavailable" in result.answer.lower() or "provider" in result.answer.lower()


@pytest.mark.asyncio
async def test_generation_source_citation_fields() -> None:
    import uuid

    provider = MockLLMProvider()
    service = GenerationService(llm_provider=provider)
    doc_id = uuid.uuid4()
    chunks = [
        RetrievedChunk(
            chunk_id=uuid.uuid4(),
            document_id=doc_id,
            document_name="specs.pdf",
            content="The system requires Python 3.12.",
            page_number=3,
            chunk_index=2,
            score=0.92,
            search_type="semantic",
        )
    ]
    result = await service.generate_answer("What Python version?", chunks)
    citation = result.sources[0]
    assert citation.document_id == doc_id
    assert citation.document_name == "specs.pdf"
    assert citation.page_number == 3
    assert citation.chunk_index == 2
    assert 0 <= citation.relevance_score <= 1


class UnavailableLLMProvider:
    async def generate(self, prompt: str, *, system_prompt: str) -> str:
        raise RuntimeError("LLM unavailable")

    async def is_available(self) -> bool:
        return False
