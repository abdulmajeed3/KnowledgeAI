"""Tests for streamed chat answers: providers, generation, service and SSE endpoint."""

from __future__ import annotations

import json
import uuid
from collections.abc import AsyncGenerator, AsyncIterator
from typing import Any

import anyio
import httpx
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.models.conversation import MessageRole
from app.providers.base import LLMProvider
from app.providers.ollama import OllamaLLMProvider
from app.providers.openai import OpenAILLMProvider
from app.repositories.conversation import ConversationRepository, MessageRepository
from app.services.conversations import ChatStreamEvent, ConversationService
from app.services.generation import GenerationResult, GenerationService, TokenDelta
from app.services.retrieval import RetrievedChunk
from tests.conftest import MockLLMProvider, UnavailableLLMProvider

# ─── Helpers ──────────────────────────────────────────────────────────────────


def _chunk(content: str = "Deployments run through the CI pipeline.") -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=uuid.uuid4(),
        document_id=uuid.uuid4(),
        document_name="ops-guide.md",
        content=content,
        page_number=2,
        chunk_index=0,
        score=0.87,
        search_type="semantic",
    )


class StreamingLLMProvider(LLMProvider):
    """Streams fixed deltas, optionally failing after ``fail_after`` of them."""

    def __init__(self, deltas: list[str], fail_after: int | None = None) -> None:
        self.deltas = deltas
        self.fail_after = fail_after

    async def generate(self, prompt: str, *, system_prompt: str) -> str:
        return "".join(self.deltas)

    async def stream(self, prompt: str, *, system_prompt: str) -> AsyncGenerator[str, None]:
        for i, delta in enumerate(self.deltas):
            if self.fail_after is not None and i == self.fail_after:
                raise RuntimeError("connection reset")
            yield delta

    async def is_available(self) -> bool:
        return True


async def _collect(stream: AsyncIterator[Any]) -> list[Any]:
    return [item async for item in stream]


def _parse_sse(body: str) -> list[tuple[str, dict[str, Any]]]:
    events = []
    for block in body.strip().split("\n\n"):
        name = data = None
        for line in block.splitlines():
            if line.startswith("event: "):
                name = line[len("event: ") :]
            elif line.startswith("data: "):
                data = json.loads(line[len("data: ") :])
        assert name is not None and data is not None, block
        events.append((name, data))
    return events


# ─── Provider default ─────────────────────────────────────────────────────────


async def test_default_stream_falls_back_to_generate() -> None:
    provider = MockLLMProvider()
    deltas = await _collect(provider.stream("question", system_prompt="sys"))
    assert deltas == [await provider.generate("question", system_prompt="sys")]


# ─── Native provider streaming (HTTP mocked) ──────────────────────────────────


def _patch_httpx(monkeypatch: pytest.MonkeyPatch, module: Any, body: str) -> list[dict[str, Any]]:
    """Route the module's httpx.AsyncClient to a mock transport; return captured requests."""
    captured: list[dict[str, Any]] = []
    real_client = httpx.AsyncClient

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(json.loads(request.content))
        return httpx.Response(200, content=body.encode())

    def factory(*args: Any, **kwargs: Any) -> httpx.AsyncClient:
        kwargs["transport"] = httpx.MockTransport(handler)
        return real_client(*args, **kwargs)

    monkeypatch.setattr(module.httpx, "AsyncClient", factory)
    return captured


async def test_ollama_stream_parses_ndjson(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.providers.ollama as ollama_module

    body = "\n".join(
        json.dumps(obj)
        for obj in [
            {"message": {"content": "Hel"}, "done": False},
            {"message": {"content": "lo"}, "done": False},
            {"message": {"content": ""}, "done": True},
        ]
    )
    captured = _patch_httpx(monkeypatch, ollama_module, body)
    provider = OllamaLLMProvider("http://ollama", "llama3.2", temperature=0.1, max_tokens=64)

    deltas = await _collect(provider.stream("q", system_prompt="sys"))

    assert deltas == ["Hel", "lo"]
    assert captured[0]["stream"] is True


async def test_ollama_stream_raises_on_error_line(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.providers.ollama as ollama_module

    _patch_httpx(monkeypatch, ollama_module, json.dumps({"error": "model not found"}))
    provider = OllamaLLMProvider("http://ollama", "llama3.2", temperature=0.1, max_tokens=64)

    with pytest.raises(RuntimeError, match="model not found"):
        await _collect(provider.stream("q", system_prompt="sys"))


async def test_openai_stream_parses_sse(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.providers.openai as openai_module

    chunks = [
        {"choices": [{"delta": {"role": "assistant"}}]},
        {"choices": [{"delta": {"content": "Hi"}}]},
        {"choices": [{"delta": {"content": " there"}}]},
        {"choices": []},
    ]
    body = "".join(f"data: {json.dumps(c)}\n\n" for c in chunks) + "data: [DONE]\n\n"
    captured = _patch_httpx(monkeypatch, openai_module, body)
    provider = OpenAILLMProvider("sk-test", "gpt-4o-mini", temperature=0.1, max_tokens=64)

    deltas = await _collect(provider.stream("q", system_prompt="sys"))

    assert deltas == ["Hi", " there"]
    assert captured[0]["stream"] is True


# ─── GenerationService.stream_answer ──────────────────────────────────────────


async def test_stream_answer_yields_deltas_then_result() -> None:
    service = GenerationService(StreamingLLMProvider(["Deploy ", "via ", "CI."]))
    items = await _collect(service.stream_answer("How do we deploy?", [_chunk()]))

    assert [i.text for i in items[:-1]] == ["Deploy ", "via ", "CI."]
    result = items[-1]
    assert isinstance(result, GenerationResult)
    assert result.answer == "Deploy via CI."
    assert len(result.sources) == 1
    assert not result.no_evidence and not result.provider_unavailable


async def test_stream_answer_no_evidence() -> None:
    service = GenerationService(StreamingLLMProvider(["unused"]))
    items = await _collect(service.stream_answer("Anything?", []))

    assert isinstance(items[0], TokenDelta)
    result = items[-1]
    assert isinstance(result, GenerationResult)
    assert result.no_evidence is True
    assert result.answer == items[0].text


async def test_stream_answer_provider_unavailable() -> None:
    service = GenerationService(UnavailableLLMProvider())
    items = await _collect(service.stream_answer("Anything?", [_chunk()]))

    result = items[-1]
    assert isinstance(result, GenerationResult)
    assert result.provider_unavailable is True
    assert result.sources  # evidence is still cited
    assert result.answer == items[0].text


async def test_stream_answer_failure_before_first_delta() -> None:
    service = GenerationService(StreamingLLMProvider(["never"], fail_after=0))
    items = await _collect(service.stream_answer("Q?", [_chunk()]))

    result = items[-1]
    assert isinstance(result, GenerationResult)
    assert result.provider_unavailable is True
    assert "unavailable" in result.answer


async def test_stream_answer_failure_mid_stream_keeps_partial_text() -> None:
    service = GenerationService(StreamingLLMProvider(["Partial ", "answer", "lost"], fail_after=2))
    items = await _collect(service.stream_answer("Q?", [_chunk()]))

    result = items[-1]
    assert isinstance(result, GenerationResult)
    assert result.answer.startswith("Partial answer")
    assert "interrupted" in result.answer
    # What the client saw is exactly what is saved.
    assert "".join(i.text for i in items[:-1]) == result.answer


# ─── ConversationService.stream_answer (with a database) ──────────────────────


class FixedRetrieval:
    def __init__(self, chunks: list[RetrievedChunk]) -> None:
        self.chunks = chunks

    async def retrieve(self, query: str, db: AsyncSession) -> tuple[list[RetrievedChunk], str]:
        return self.chunks, "semantic"


class FailingRetrieval:
    async def retrieve(self, query: str, db: AsyncSession) -> tuple[list[RetrievedChunk], str]:
        raise RuntimeError("database went away")


def _conv_service(retrieval: Any, llm: LLMProvider, settings: Settings) -> ConversationService:
    return ConversationService(
        settings=settings,
        retrieval_service=retrieval,
        generation_service=GenerationService(llm),
    )


async def test_service_stream_emits_events_and_persists(
    db_session: AsyncSession, test_settings: Settings
) -> None:
    service = _conv_service(
        FixedRetrieval([_chunk()]), StreamingLLMProvider(["Use ", "CI."]), test_settings
    )
    conv = await service.prepare_question("How do we deploy?", None, db_session)

    events: list[ChatStreamEvent] = await _collect(
        service.stream_answer("How do we deploy?", conv.id, db_session)
    )

    names = [e.event for e in events]
    assert names == ["sources", "token", "token", "done"]
    assert events[0].data["sources"][0]["document_name"] == "ops-guide.md"
    done = events[-1].data
    assert done["answer"] == "Use CI."
    assert done["conversation_id"] == str(conv.id)

    messages = await MessageRepository(db_session).list_by_conversation(conv.id)
    assert [m.role for m in messages] == [MessageRole.user, MessageRole.assistant]
    assert messages[1].content == "Use CI."
    assert str(messages[1].id) == done["message_id"]
    assert messages[1].sources and messages[1].sources[0]["page_number"] == 2


async def test_service_stream_emits_error_on_unexpected_failure(
    db_session: AsyncSession, test_settings: Settings
) -> None:
    service = _conv_service(FailingRetrieval(), StreamingLLMProvider(["x"]), test_settings)
    conv = await ConversationRepository(db_session).create("Errors")
    await db_session.commit()

    events = await _collect(service.stream_answer("Q?", conv.id, db_session))

    assert [e.event for e in events] == ["error"]
    assert "database" not in events[0].data["detail"]  # internal details are not leaked


class BlockingLLMProvider(LLMProvider):
    """Yields one delta, then blocks until cancelled; records that it was closed."""

    def __init__(self) -> None:
        self.closed = False

    async def generate(self, prompt: str, *, system_prompt: str) -> str:
        return ""

    async def stream(self, prompt: str, *, system_prompt: str) -> AsyncGenerator[str, None]:
        try:
            yield "Half an "
            await anyio.sleep_forever()
            yield "never reached"
        finally:
            self.closed = True

    async def is_available(self) -> bool:
        return True


async def _assistant_messages(db: AsyncSession, conv_id: uuid.UUID) -> list[str]:
    messages = await MessageRepository(db).list_by_conversation(conv_id)
    return [m.content for m in messages if m.role == MessageRole.assistant]


async def test_service_stream_closed_early_saves_partial_answer(
    db_session: AsyncSession, test_settings: Settings
) -> None:
    service = _conv_service(
        FixedRetrieval([_chunk()]), StreamingLLMProvider(["Half ", "done ", "x"]), test_settings
    )
    conv = await service.prepare_question("Q?", None, db_session)

    events = service.stream_answer("Q?", conv.id, db_session)
    async for event in events:
        if event.event == "token":
            break  # client stops after the first token
    await events.aclose()

    assert await _assistant_messages(db_session, conv.id) == [
        "Half \n\n[Stopped before the answer was complete.]"
    ]


async def test_service_stream_closed_before_tokens_saves_stopped_marker(
    db_session: AsyncSession, test_settings: Settings
) -> None:
    service = _conv_service(
        FixedRetrieval([_chunk()]), StreamingLLMProvider(["unused"]), test_settings
    )
    conv = await service.prepare_question("Q?", None, db_session)

    events = service.stream_answer("Q?", conv.id, db_session)
    first = await events.__anext__()
    assert first.event == "sources"
    await events.aclose()

    assert await _assistant_messages(db_session, conv.id) == [
        "[Stopped before an answer was generated.]"
    ]


async def test_service_stream_cancelled_saves_partial_and_closes_provider(
    db_session: AsyncSession, test_settings: Settings
) -> None:
    """Mirror Starlette's disconnect handling: the consuming task is cancelled by a
    cancel scope while the model is mid-answer."""
    llm = BlockingLLMProvider()
    service = _conv_service(FixedRetrieval([_chunk()]), llm, test_settings)
    conv = await service.prepare_question("Q?", None, db_session)
    got_token = anyio.Event()

    async def consume() -> None:
        async for event in service.stream_answer("Q?", conv.id, db_session):
            if event.event == "token":
                got_token.set()

    async with anyio.create_task_group() as tg:
        tg.start_soon(consume)
        await got_token.wait()
        tg.cancel_scope.cancel()

    assert llm.closed
    assert await _assistant_messages(db_session, conv.id) == [
        "Half an \n\n[Stopped before the answer was complete.]"
    ]


# ─── SSE endpoint ─────────────────────────────────────────────────────────────


async def test_stream_endpoint_no_evidence(client: AsyncClient) -> None:
    create = await client.post("/api/v1/conversations", json={})
    conv_id = create.json()["id"]

    response = await client.post(
        f"/api/v1/conversations/{conv_id}/messages/stream",
        json={"question": "What is the deployment process?"},
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    events = _parse_sse(response.text)
    assert [name for name, _ in events] == ["sources", "token", "done"]
    assert events[0][1] == {"sources": []}
    done = events[-1][1]
    assert done["no_evidence"] is True
    assert done["answer"] == events[1][1]["content"]

    msgs = (await client.get(f"/api/v1/conversations/{conv_id}/messages")).json()
    assert [m["role"] for m in msgs] == ["user", "assistant"]
    assert msgs[1]["id"] == done["message_id"]

    detail = (await client.get(f"/api/v1/conversations/{conv_id}")).json()
    assert detail["title"] == "What is the deployment process?"


async def test_stream_endpoint_unknown_conversation(client: AsyncClient) -> None:
    response = await client.post(
        f"/api/v1/conversations/{uuid.uuid4()}/messages/stream",
        json={"question": "Hello?"},
    )
    assert response.status_code == 404


async def test_stream_endpoint_rejects_long_question(client: AsyncClient) -> None:
    conv_id = (await client.post("/api/v1/conversations", json={})).json()["id"]
    response = await client.post(
        f"/api/v1/conversations/{conv_id}/messages/stream",
        json={"question": "x" * 3000},
    )
    assert response.status_code == 422
