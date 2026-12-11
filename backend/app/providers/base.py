"""Abstract base classes for embedding and LLM providers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import AsyncGenerator


class EmbeddingProvider(ABC):
    """Provider interface for generating text embeddings."""

    @property
    @abstractmethod
    def dimensions(self) -> int:
        """Number of dimensions in embedding vectors."""

    @abstractmethod
    async def embed_text(self, text: str) -> list[float]:
        """Generate an embedding for a single text."""

    @abstractmethod
    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        """Generate embeddings for a list of texts."""

    @abstractmethod
    async def is_available(self) -> bool:
        """Return True if the provider is reachable and the model is loaded."""


class LLMProvider(ABC):
    """Provider interface for language model generation."""

    @abstractmethod
    async def generate(self, prompt: str, *, system_prompt: str) -> str:
        """Generate a response given a user prompt and system instructions."""

    async def stream(self, prompt: str, *, system_prompt: str) -> AsyncGenerator[str, None]:
        """Yield the response incrementally as text deltas.

        Providers with native streaming override this. The default falls back to
        ``generate`` and yields the whole answer as a single delta, so every
        provider can be used with the streaming chat endpoint.
        """
        yield await self.generate(prompt, system_prompt=system_prompt)

    @abstractmethod
    async def is_available(self) -> bool:
        """Return True if the provider is reachable and the model is loaded."""


class NullEmbeddingProvider(EmbeddingProvider):
    """Placeholder that raises a clear error when embeddings are not configured."""

    @property
    def dimensions(self) -> int:
        return 768

    async def embed_text(self, text: str) -> list[float]:
        raise RuntimeError(
            "No embedding provider is configured. Set EMBEDDING_PROVIDER to 'ollama' or"
            " 'openai' and ensure the provider is reachable."
        )

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        raise RuntimeError(
            "No embedding provider is configured. Set EMBEDDING_PROVIDER to 'ollama' or"
            " 'openai' and ensure the provider is reachable."
        )

    async def is_available(self) -> bool:
        return False


class NullLLMProvider(LLMProvider):
    """Placeholder that raises a clear error when LLM is not configured."""

    async def generate(self, prompt: str, *, system_prompt: str) -> str:
        raise RuntimeError(
            "No LLM provider is configured. Set LLM_PROVIDER to 'ollama' or 'openai'"
            " and ensure the provider is reachable."
        )

    async def is_available(self) -> bool:
        return False
