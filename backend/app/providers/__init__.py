"""Provider factory — instantiate embedding and LLM providers from settings."""

from __future__ import annotations

from app.core.config import Settings
from app.providers.base import (
    EmbeddingProvider,
    LLMProvider,
    NullEmbeddingProvider,
    NullLLMProvider,
)


def get_embedding_provider(settings: Settings) -> EmbeddingProvider:
    if settings.embedding_provider == "ollama":
        from app.providers.ollama import OllamaEmbeddingProvider

        return OllamaEmbeddingProvider(
            base_url=settings.ollama_base_url,
            model=settings.embedding_model,
            embedding_dimensions=settings.embedding_dimensions,
        )
    elif settings.embedding_provider == "openai":
        if not settings.openai_api_key:
            raise ValueError("OPENAI_API_KEY must be set when EMBEDDING_PROVIDER=openai")
        from app.providers.openai import OpenAIEmbeddingProvider

        return OpenAIEmbeddingProvider(
            api_key=settings.openai_api_key,
            model=settings.openai_embedding_model,
            embedding_dimensions=settings.openai_embedding_dimensions,
        )
    else:
        return NullEmbeddingProvider()


def get_llm_provider(settings: Settings) -> LLMProvider:
    if settings.llm_provider == "ollama":
        from app.providers.ollama import OllamaLLMProvider

        return OllamaLLMProvider(
            base_url=settings.ollama_base_url,
            model=settings.llm_model,
            temperature=settings.llm_temperature,
            max_tokens=settings.llm_max_tokens,
        )
    elif settings.llm_provider == "openai":
        if not settings.openai_api_key:
            raise ValueError("OPENAI_API_KEY must be set when LLM_PROVIDER=openai")
        from app.providers.openai import OpenAILLMProvider

        return OpenAILLMProvider(
            api_key=settings.openai_api_key,
            model=settings.llm_model,
            temperature=settings.llm_temperature,
            max_tokens=settings.llm_max_tokens,
        )
    else:
        return NullLLMProvider()
