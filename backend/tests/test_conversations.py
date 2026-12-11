"""Tests for conversation creation, chat, and message history."""

from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_list_conversations_empty(client: AsyncClient) -> None:
    response = await client.get("/api/v1/conversations")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 0
    assert data["items"] == []


@pytest.mark.asyncio
async def test_create_conversation(client: AsyncClient) -> None:
    response = await client.post("/api/v1/conversations", json={"title": "Test Chat"})
    assert response.status_code == 201
    data = response.json()
    assert data["title"] == "Test Chat"
    assert "id" in data


@pytest.mark.asyncio
async def test_create_conversation_no_title(client: AsyncClient) -> None:
    response = await client.post("/api/v1/conversations", json={})
    assert response.status_code == 201
    data = response.json()
    assert data["title"] == "New Conversation"


@pytest.mark.asyncio
async def test_get_conversation_not_found(client: AsyncClient) -> None:
    response = await client.get(f"/api/v1/conversations/{uuid.uuid4()}")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_rename_conversation(client: AsyncClient) -> None:
    create = await client.post("/api/v1/conversations", json={"title": "Original"})
    conv_id = create.json()["id"]

    patch = await client.patch(
        f"/api/v1/conversations/{conv_id}",
        json={"title": "Renamed"},
    )
    assert patch.status_code == 200
    assert patch.json()["title"] == "Renamed"


@pytest.mark.asyncio
async def test_delete_conversation(client: AsyncClient) -> None:
    create = await client.post("/api/v1/conversations", json={"title": "To Delete"})
    conv_id = create.json()["id"]

    delete = await client.delete(f"/api/v1/conversations/{conv_id}")
    assert delete.status_code == 204

    get = await client.get(f"/api/v1/conversations/{conv_id}")
    assert get.status_code == 404


@pytest.mark.asyncio
async def test_conversation_list_after_create(client: AsyncClient) -> None:
    await client.post("/api/v1/conversations", json={"title": "Conv A"})
    await client.post("/api/v1/conversations", json={"title": "Conv B"})

    response = await client.get("/api/v1/conversations")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] >= 2


@pytest.mark.asyncio
async def test_submit_message_no_evidence(client: AsyncClient) -> None:
    """When no documents exist, answer should be no-evidence message."""
    create = await client.post("/api/v1/conversations", json={"title": "RAG Test"})
    conv_id = create.json()["id"]

    response = await client.post(
        f"/api/v1/conversations/{conv_id}/messages",
        json={"question": "What is the deployment process?"},
    )
    assert response.status_code == 201
    data = response.json()
    assert "answer" in data
    assert data["no_evidence"] is True
    assert data["conversation_id"] == conv_id
    assert "message_id" in data


@pytest.mark.asyncio
async def test_submit_message_to_nonexistent_conversation(client: AsyncClient) -> None:
    response = await client.post(
        f"/api/v1/conversations/{uuid.uuid4()}/messages",
        json={"question": "Hello?"},
    )
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_message_history_persisted(client: AsyncClient) -> None:
    create = await client.post("/api/v1/conversations", json={})
    conv_id = create.json()["id"]

    await client.post(
        f"/api/v1/conversations/{conv_id}/messages",
        json={"question": "First question"},
    )
    await client.post(
        f"/api/v1/conversations/{conv_id}/messages",
        json={"question": "Second question"},
    )

    msgs_resp = await client.get(f"/api/v1/conversations/{conv_id}/messages")
    assert msgs_resp.status_code == 200
    messages = msgs_resp.json()
    # Each question generates a user + assistant message pair
    assert len(messages) >= 4

    roles = [m["role"] for m in messages]
    assert "user" in roles
    assert "assistant" in roles


@pytest.mark.asyncio
async def test_conversation_auto_titled(client: AsyncClient) -> None:
    create = await client.post("/api/v1/conversations", json={})
    conv_id = create.json()["id"]
    assert create.json()["title"] == "New Conversation"

    await client.post(
        f"/api/v1/conversations/{conv_id}/messages",
        json={"question": "Tell me about the authentication system"},
    )

    detail = await client.get(f"/api/v1/conversations/{conv_id}")
    assert detail.status_code == 200
    # Title should have been updated from first question
    assert detail.json()["title"] != "New Conversation"


@pytest.mark.asyncio
async def test_conversation_detail_includes_messages(client: AsyncClient) -> None:
    create = await client.post("/api/v1/conversations", json={"title": "Detail Test"})
    conv_id = create.json()["id"]

    await client.post(
        f"/api/v1/conversations/{conv_id}/messages",
        json={"question": "A simple question"},
    )

    detail = await client.get(f"/api/v1/conversations/{conv_id}")
    assert detail.status_code == 200
    data = detail.json()
    assert "messages" in data
    assert len(data["messages"]) >= 2


@pytest.mark.asyncio
async def test_question_too_long_rejected(client: AsyncClient) -> None:
    create = await client.post("/api/v1/conversations", json={})
    conv_id = create.json()["id"]

    long_q = "x" * 3000
    response = await client.post(
        f"/api/v1/conversations/{conv_id}/messages",
        json={"question": long_q},
    )
    assert response.status_code == 422
