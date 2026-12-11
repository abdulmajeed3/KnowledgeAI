"""OpenAI provider for embeddings and LLM generation."""

from __future__ import annotations

import json
import logging
from collections.abc import AsyncGenerator
from typing import Any

import httpx

from app.providers.base import EmbeddingProvider, LLMProvider

logger = logging.getLogger(__name__)

_OPENAI_API_BASE = "https://api.openai.com/v1"
_TIMEOUT = 60.0


class OpenAIEmbeddingProvider(EmbeddingProvider):
    def __init__(self, api_key: str, model: str, embedding_dimensions: int) -> None:
        self._api_key = api_key
        self._model = model
        self._dimensions = embedding_dimensions

    @property
    def dimensions(self) -> int:
        return self._dimensions

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }

    async def embed_text(self, text: str) -> list[float]:
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            resp = await client.post(
                f"{_OPENAI_API_BASE}/embeddings",
                headers=self._headers(),
                json={"model": self._model, "input": text},
            )
            resp.raise_for_status()
            data = resp.json()
            return list(data["data"][0]["embedding"])

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            resp = await client.post(
                f"{_OPENAI_API_BASE}/embeddings",
                headers=self._headers(),
                json={"model": self._model, "input": texts},
            )
            resp.raise_for_status()
            data = resp.json()
            sorted_items = sorted(data["data"], key=lambda x: x["index"])
            return [item["embedding"] for item in sorted_items]

    async def is_available(self) -> bool:
        if not self._api_key:
            return False
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(
                    f"{_OPENAI_API_BASE}/models/{self._model}",
                    headers=self._headers(),
                )
                return resp.status_code == 200
        except Exception as exc:
            logger.debug("OpenAI embedding not available: %s", exc)
            return False


class OpenAILLMProvider(LLMProvider):
    def __init__(self, api_key: str, model: str, temperature: float, max_tokens: int) -> None:
        self._api_key = api_key
        self._model = model
        self._temperature = temperature
        self._max_tokens = max_tokens

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }

    def _chat_payload(self, prompt: str, system_prompt: str, *, stream: bool) -> dict[str, Any]:
        return {
            "model": self._model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt},
            ],
            "temperature": self._temperature,
            "max_tokens": self._max_tokens,
            "stream": stream,
        }

    async def generate(self, prompt: str, *, system_prompt: str) -> str:
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            resp = await client.post(
                f"{_OPENAI_API_BASE}/chat/completions",
                headers=self._headers(),
                json=self._chat_payload(prompt, system_prompt, stream=False),
            )
            resp.raise_for_status()
            data = resp.json()
            return str(data["choices"][0]["message"]["content"])

    async def stream(self, prompt: str, *, system_prompt: str) -> AsyncGenerator[str, None]:
        # OpenAI streams Server-Sent Events: "data: {...}" lines ending with "data: [DONE]".
        async with (
            httpx.AsyncClient(timeout=_TIMEOUT) as client,
            client.stream(
                "POST",
                f"{_OPENAI_API_BASE}/chat/completions",
                headers=self._headers(),
                json=self._chat_payload(prompt, system_prompt, stream=True),
            ) as resp,
        ):
            resp.raise_for_status()
            async for line in resp.aiter_lines():
                if not line.startswith("data:"):
                    continue
                payload = line[len("data:") :].strip()
                if payload == "[DONE]":
                    break
                data = json.loads(payload)
                choices = data.get("choices") or []
                if not choices:
                    continue
                delta = (choices[0].get("delta") or {}).get("content")
                if delta:
                    yield str(delta)

    async def is_available(self) -> bool:
        if not self._api_key:
            return False
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(
                    f"{_OPENAI_API_BASE}/models",
                    headers=self._headers(),
                )
                return resp.status_code == 200
        except Exception as exc:
            logger.debug("OpenAI LLM not available: %s", exc)
            return False
