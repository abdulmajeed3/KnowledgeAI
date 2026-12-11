"""Conversation and chat endpoints."""

from __future__ import annotations

import json
import logging
import math
import uuid
from collections.abc import AsyncIterator
from contextlib import aclosing

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from app.api.dependencies import ConvServiceDep, DbDep, PaginationDep
from app.repositories.conversation import ConversationRepository, MessageRepository
from app.schemas.conversation import (
    ChatRequest,
    ChatResponse,
    ConversationCreate,
    ConversationDetailResponse,
    ConversationListResponse,
    ConversationResponse,
    ConversationUpdate,
    MessageResponse,
)
from app.services.conversations import ChatStreamEvent

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/conversations", tags=["conversations"])


@router.post("", response_model=ConversationResponse, status_code=201)
async def create_conversation(body: ConversationCreate, db: DbDep) -> ConversationResponse:
    conv_repo = ConversationRepository(db)
    title = body.title or "New Conversation"
    conv = await conv_repo.create(title)
    await db.commit()
    await db.refresh(conv)
    return ConversationResponse(
        id=conv.id,
        title=conv.title,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        message_count=0,
    )


@router.get("", response_model=ConversationListResponse)
async def list_conversations(
    db: DbDep,
    pagination: PaginationDep,
) -> ConversationListResponse:
    conv_repo = ConversationRepository(db)
    rows, total = await conv_repo.list(page=pagination.page, page_size=pagination.page_size)
    pages = math.ceil(total / pagination.page_size) if total > 0 else 1
    return ConversationListResponse(
        items=[
            ConversationResponse(
                id=conv.id,
                title=conv.title,
                created_at=conv.created_at,
                updated_at=conv.updated_at,
                message_count=count,
            )
            for conv, count in rows
        ],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        pages=pages,
    )


@router.get("/{conversation_id}", response_model=ConversationDetailResponse)
async def get_conversation(conversation_id: uuid.UUID, db: DbDep) -> ConversationDetailResponse:
    conv_repo = ConversationRepository(db)
    conv = await conv_repo.get_with_messages(conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")

    messages = [
        MessageResponse(
            id=m.id,
            conversation_id=m.conversation_id,
            role=m.role,
            content=m.content,
            sources=m.sources,
            created_at=m.created_at,
        )
        for m in conv.messages
    ]
    return ConversationDetailResponse(
        id=conv.id,
        title=conv.title,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        messages=messages,
    )


@router.patch("/{conversation_id}", response_model=ConversationResponse)
async def rename_conversation(
    conversation_id: uuid.UUID,
    body: ConversationUpdate,
    db: DbDep,
) -> ConversationResponse:
    conv_repo = ConversationRepository(db)
    conv = await conv_repo.get(conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    updated = await conv_repo.update_title(conversation_id, body.title)
    await db.commit()
    if not updated:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    count = await conv_repo.get_message_count(conversation_id)
    return ConversationResponse(
        id=updated.id,
        title=updated.title,
        created_at=updated.created_at,
        updated_at=updated.updated_at,
        message_count=count,
    )


@router.delete("/{conversation_id}", status_code=204)
async def delete_conversation(conversation_id: uuid.UUID, db: DbDep) -> None:
    conv_repo = ConversationRepository(db)
    conv = await conv_repo.get(conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    await conv_repo.delete(conversation_id)


@router.post("/{conversation_id}/messages", response_model=ChatResponse, status_code=201)
async def submit_message(
    conversation_id: uuid.UUID,
    body: ChatRequest,
    db: DbDep,
    conv_service: ConvServiceDep,
) -> ChatResponse:
    # Ensure conversation exists (let service create new if conversation_id doesn't match body)
    conv_repo = ConversationRepository(db)
    conv = await conv_repo.get(conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")

    try:
        result = await conv_service.submit_question(
            question=body.question,
            conversation_id=conversation_id,
            db=db,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    await db.commit()
    return result


def _format_sse(event: ChatStreamEvent) -> str:
    return f"event: {event.event}\ndata: {json.dumps(event.data, ensure_ascii=False)}\n\n"


@router.post(
    "/{conversation_id}/messages/stream",
    summary="Submit a question and stream the answer (Server-Sent Events)",
    response_class=StreamingResponse,
    responses={
        200: {
            "content": {"text/event-stream": {}},
            "description": (
                "A stream of `sources`, `token`… and finally `done` events (or a single "
                "`error` event). The `done` payload has the same shape as the "
                "non-streaming response."
            ),
        },
        404: {"description": "Conversation not found."},
        422: {"description": "Invalid question."},
    },
)
async def stream_message(
    conversation_id: uuid.UUID,
    body: ChatRequest,
    db: DbDep,
    conv_service: ConvServiceDep,
) -> StreamingResponse:
    # Validate and save the user message before the stream opens, so these
    # failures are reported with a real HTTP status instead of an SSE event.
    conv_repo = ConversationRepository(db)
    if not await conv_repo.get(conversation_id):
        raise HTTPException(status_code=404, detail="Conversation not found.")
    try:
        await conv_service.prepare_question(body.question, conversation_id, db)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    await db.commit()

    async def event_stream() -> AsyncIterator[str]:
        # aclosing: if the client goes away, close the service stream right away so it
        # saves the partial answer and stops the model, instead of waiting for GC.
        events = conv_service.stream_answer(body.question, conversation_id, db)
        async with aclosing(events):
            async for event in events:
                yield _format_sse(event)

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",  # stop nginx-style proxies from buffering the stream
        },
    )


@router.get("/{conversation_id}/messages", response_model=list[MessageResponse])
async def list_messages(conversation_id: uuid.UUID, db: DbDep) -> list[MessageResponse]:
    conv_repo = ConversationRepository(db)
    conv = await conv_repo.get(conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")

    msg_repo = MessageRepository(db)
    messages = await msg_repo.list_by_conversation(conversation_id)
    return [
        MessageResponse(
            id=m.id,
            conversation_id=m.conversation_id,
            role=m.role,
            content=m.content,
            sources=m.sources,
            created_at=m.created_at,
        )
        for m in messages
    ]
