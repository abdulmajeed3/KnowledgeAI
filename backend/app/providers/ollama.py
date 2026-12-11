"""Ollama provider for local embeddings and LLM generation."""

from __future__ import annotations

import json
import logging
from collections.abc import AsyncGenerator
from typing import Any

import httpx

from app.providers.base import EmbeddingProvider, LLMProvider

logger = logging.getLogger(__name__)

_CONNECT_TIMEOUT = 10.0
_EMBED_TIMEOUT = 60.0
_GENERATE_TIMEOUT = 180.0


class OllamaEmbeddingProvider(EmbeddingProvider):
    def __init__(self, base_url: str, model: str, embedding_dimensions: int) -> None:
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._dimensions = embedding_dimensions

    @property
    def dimensions(self) -> int:
        return self._dimensions

    async def embed_text(self, text: str) -> list[float]:
        async with httpx.AsyncClient(timeout=_EMBED_TIMEOUT) as client:
            resp = await client.post(
                f"{self._base_url}/api/embeddings",
                json={"model": self._model, "prompt": text},
            )
            resp.raise_for_status()
            data = resp.json()
            return list(data["embedding"])

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        results = []
        for text in texts:
            results.append(await self.embed_text(text))
        return results

    async def is_available(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=_CONNECT_TIMEOUT) as client:
                resp = await client.get(f"{self._base_url}/api/tags")
                resp.raise_for_status()
                data = resp.json()
                models = [m["name"] for m in data.get("models", [])]
                # Accept both "nomic-embed-text" and "nomic-embed-text:latest"
                return any(m == self._model or m.startswith(f"{self._model}:") for m in models)
        except Exception as exc:
            logger.debug("Ollama embedding not available: %s", exc)
            return False


class OllamaLLMProvider(LLMProvider):
    def __init__(self, base_url: str, model: str, temperature: float, max_tokens: int) -> None:
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._temperature = temperature
        self._max_tokens = max_tokens

    def _chat_payload(self, prompt: str, system_prompt: str, *, stream: bool) -> dict[str, Any]:
        return {
            "model": self._model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt},
            ],
            "options": {
                "temperature": self._temperature,
                "num_predict": self._max_tokens,
            },
            "stream": stream,
        }

    async def generate(self, prompt: str, *, system_prompt: str) -> str:
        async with httpx.AsyncClient(timeout=_GENERATE_TIMEOUT) as client:
            resp = await client.post(
                f"{self._base_url}/api/chat",
                json=self._chat_payload(prompt, system_prompt, stream=False),
            )
            resp.raise_for_status()
            data = resp.json()
            return str(data["message"]["content"])

    async def stream(self, prompt: str, *, system_prompt: str) -> AsyncGenerator[str, None]:
        # Ollama streams newline-delimited JSON objects; the last one has "done": true.
        async with (
            httpx.AsyncClient(timeout=_GENERATE_TIMEOUT) as client,
            client.stream(
                "POST",
                f"{self._base_url}/api/chat",
                json=self._chat_payload(prompt, system_prompt, stream=True),
            ) as resp,
        ):
            resp.raise_for_status()
            async for line in resp.aiter_lines():
                if not line.strip():
                    continue
                data = json.loads(line)
                if "error" in data:
                    raise RuntimeError(f"Ollama error: {data['error']}")
                delta = data.get("message", {}).get("content", "")
                if delta:
                    yield str(delta)
                if data.get("done"):
                    break

    async def is_available(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=_CONNECT_TIMEOUT) as client:
                resp = await client.get(f"{self._base_url}/api/tags")
                resp.raise_for_status()
                data = resp.json()
                models = [m["name"] for m in data.get("models", [])]
                return any(m == self._model or m.startswith(f"{self._model}:") for m in models)
        except Exception as exc:
            logger.debug("Ollama LLM not available: %s", exc)
            return False
