"""Pytest fixtures for KnowledgeAI backend tests."""

from __future__ import annotations

import io
from collections.abc import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import Settings, get_settings
from app.db.base import Base
from app.db.session import get_db
from app.main import create_app
from app.providers.base import EmbeddingProvider, LLMProvider

# ─── Test database (SQLite in-memory via aiosqlite) ───────────────────────────

TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"


@pytest.fixture(scope="session")
def test_settings() -> Settings:
    return Settings(
        postgres_host="localhost",
        postgres_db="knowledgeai_test",
        embedding_provider="none",
        llm_provider="none",
        app_debug=False,
        app_log_level="WARNING",
    )


@pytest_asyncio.fixture(scope="function")
async def test_engine():
    engine = create_async_engine(
        TEST_DATABASE_URL,
        echo=False,
        connect_args={"check_same_thread": False},
    )
    # SQLite doesn't have pgvector; we skip vector columns in test schema
    # by using the Base metadata which references the real models.
    # For unit tests that don't need vector search, this is sufficient.
    async with engine.begin() as conn:
        # Patch: SQLite doesn't understand PostgreSQL-specific types
        # We use a simple text representation for embeddings in tests
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture(scope="function")
async def db_session(test_engine) -> AsyncGenerator[AsyncSession, None]:
    factory = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as session:
        yield session
        await session.rollback()


# ─── Mock providers ───────────────────────────────────────────────────────────


class MockEmbeddingProvider(EmbeddingProvider):
    """Returns deterministic fake 768-dim embeddings for tests."""

    @property
    def dimensions(self) -> int:
        return 768

    async def embed_text(self, text: str) -> list[float]:
        seed = sum(ord(c) for c in text[:50])
        return [(seed % 100) / 100.0] * 768

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        return [await self.embed_text(t) for t in texts]

    async def is_available(self) -> bool:
        return True


class MockLLMProvider(LLMProvider):
    """Returns a deterministic fake LLM answer for tests."""

    async def generate(self, prompt: str, *, system_prompt: str) -> str:
        return f"[TEST ANSWER] Based on the provided context: {prompt[:80]}..."

    async def is_available(self) -> bool:
        return True


class UnavailableEmbeddingProvider(EmbeddingProvider):
    @property
    def dimensions(self) -> int:
        return 768

    async def embed_text(self, text: str) -> list[float]:
        raise RuntimeError("Embedding provider unavailable")

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        raise RuntimeError("Embedding provider unavailable")

    async def is_available(self) -> bool:
        return False


class UnavailableLLMProvider(LLMProvider):
    async def generate(self, prompt: str, *, system_prompt: str) -> str:
        raise RuntimeError("LLM provider unavailable")

    async def is_available(self) -> bool:
        return False


@pytest.fixture
def mock_embedding_provider() -> MockEmbeddingProvider:
    return MockEmbeddingProvider()


@pytest.fixture
def mock_llm_provider() -> MockLLMProvider:
    return MockLLMProvider()


# ─── Test files ───────────────────────────────────────────────────────────────


@pytest.fixture
def sample_txt_content() -> bytes:
    return b"This is a sample text document.\n\nIt has multiple paragraphs.\n\nEach paragraph contains some information about the topic at hand."  # noqa: E501


@pytest.fixture
def sample_md_content() -> bytes:
    return (
        b"# Sample Document\n\nThis is **bold** and *italic*.\n\n## Section 2\n\nMore content here."
    )


@pytest.fixture
def sample_txt_file(sample_txt_content: bytes) -> io.BytesIO:
    buf = io.BytesIO(sample_txt_content)
    buf.name = "test.txt"
    return buf


@pytest.fixture
def sample_md_file(sample_md_content: bytes) -> io.BytesIO:
    buf = io.BytesIO(sample_md_content)
    buf.name = "test.md"
    return buf


# ─── HTTP test client ─────────────────────────────────────────────────────────


@pytest_asyncio.fixture(scope="function")
async def client(
    db_session: AsyncSession, test_settings: Settings
) -> AsyncGenerator[AsyncClient, None]:
    """HTTP client with overridden database and settings."""
    app = create_app()

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    def override_get_settings() -> Settings:
        return test_settings

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = override_get_settings

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://testserver",
    ) as ac:
        yield ac

    app.dependency_overrides.clear()
