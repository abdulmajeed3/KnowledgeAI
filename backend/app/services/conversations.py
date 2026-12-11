"""Conversation service — question submission and conversation lifecycle."""

from __future__ import annotations

import logging
import uuid
from collections.abc import AsyncGenerator
from contextlib import aclosing
from dataclasses import dataclass
from typing import Any

import anyio
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.models.conversation import Conversation, Message, MessageRole
from app.repositories.conversation import ConversationRepository, MessageRepository
from app.schemas.conversation import ChatResponse, ConversationResponse, SourceCitation
from app.services.generation import GenerationResult, GenerationService
from app.services.retrieval import RetrievalService

logger = logging.getLogger(__name__)

_STOPPED_NOTE = "\n\n[Stopped before the answer was complete.]"
_STOPPED_EMPTY = "[Stopped before an answer was generated.]"


@dataclass
class ChatStreamEvent:
    """One Server-Sent Event of a streamed chat answer.

    ``event`` is one of: ``sources``, ``token``, ``done``, ``error``.
    """

    event: str
    data: dict[str, Any]


class ConversationService:
    def __init__(
        self,
        settings: Settings,
        retrieval_service: RetrievalService,
        generation_service: GenerationService,
    ) -> None:
        self._settings = settings
        self._retrieval = retrieval_service
        self._generation = generation_service

    async def prepare_question(
        self,
        question: str,
        conversation_id: uuid.UUID | None,
        db: AsyncSession,
    ) -> Conversation:
        """Validate the question, get or create the conversation, and save the user message.

        Raises ``ValueError`` for an over-long question or an unknown conversation.
        """
        if len(question) > self._settings.api_max_question_length:
            raise ValueError(
                f"Question exceeds maximum length of {self._settings.api_max_question_length}"
                " characters."
            )

        conv_repo = ConversationRepository(db)
        msg_repo = MessageRepository(db)

        # Get or create conversation
        if conversation_id:
            conv = await conv_repo.get(conversation_id)
            if not conv:
                raise ValueError(f"Conversation {conversation_id} not found.")
        else:
            conv = await conv_repo.create("New Conversation")

        # Auto-title from first user message
        if conv.title == "New Conversation":
            auto_title = question[:60].rstrip() + ("…" if len(question) > 60 else "")
            await conv_repo.update_title(conv.id, auto_title)

        # Persist user message
        await msg_repo.create(
            conversation_id=conv.id,
            role=MessageRole.user,
            content=question,
        )
        return conv

    async def submit_question(
        self,
        question: str,
        conversation_id: uuid.UUID | None,
        db: AsyncSession,
    ) -> ChatResponse:
        conv = await self.prepare_question(question, conversation_id, db)
        msg_repo = MessageRepository(db)
        conv_repo = ConversationRepository(db)

        # Retrieve
        chunks, _search_type = await self._retrieval.retrieve(question, db)

        # Generate
        result = await self._generation.generate_answer(question, chunks)

        # Persist assistant message with sources
        sources_json = [s.model_dump(mode="json") for s in result.sources]
        assistant_msg = await msg_repo.create(
            conversation_id=conv.id,
            role=MessageRole.assistant,
            content=result.answer,
            sources=sources_json if sources_json else None,
        )

        await conv_repo.touch(conv.id)

        return ChatResponse(
            answer=result.answer,
            sources=result.sources,
            conversation_id=conv.id,
            message_id=assistant_msg.id,
            no_evidence=result.no_evidence,
            provider_unavailable=result.provider_unavailable,
        )

    async def stream_answer(
        self,
        question: str,
        conversation_id: uuid.UUID,
        db: AsyncSession,
    ) -> AsyncGenerator[ChatStreamEvent, None]:
        """Retrieve evidence and stream the answer for a question already saved by
        ``prepare_question``.

        Emits ``sources`` once retrieval finishes, ``token`` for each text delta, then
        ``done`` after the assistant message is saved. Unexpected failures emit a
        single ``error`` event instead of ``done``.

        If the stream is abandoned early (the client disconnected or pressed Stop),
        the text produced so far is still saved, marked as stopped, so the stored
        conversation never has a question without an answer.
        """
        parts: list[str] = []
        sources: list[SourceCitation] = []
        finished = False
        try:
            chunks, _search_type = await self._retrieval.retrieve(question, db)
            sources = self._generation.build_sources(chunks)
            yield ChatStreamEvent(
                "sources", {"sources": [s.model_dump(mode="json") for s in sources]}
            )

            result: GenerationResult | None = None
            async with aclosing(self._generation.stream_answer(question, chunks)) as stream:
                async for item in stream:
                    if isinstance(item, GenerationResult):
                        result = item
                    else:
                        parts.append(item.text)
                        yield ChatStreamEvent("token", {"content": item.text})
            if result is None:  # pragma: no cover - stream_answer always ends with a result
                raise RuntimeError("Generation stream ended without a result.")

            assistant_msg = await self._save_answer(
                db, conversation_id, result.answer, result.sources
            )
            finished = True
        except Exception:
            finished = True  # reported to the client; nothing partial to save
            logger.exception("Streaming answer failed for conversation %s", conversation_id)
            await db.rollback()
            yield ChatStreamEvent(
                "error", {"detail": "An error occurred while generating the answer."}
            )
            return
        finally:
            if not finished:
                # Abandoned mid-stream. Shield the save: under a cancelled task every
                # await would otherwise be cancelled again before it could complete.
                with anyio.CancelScope(shield=True):
                    note = _STOPPED_NOTE if parts else _STOPPED_EMPTY
                    try:
                        await self._save_answer(db, conversation_id, "".join(parts) + note, sources)
                    except Exception:
                        logger.exception(
                            "Could not save stopped answer for conversation %s",
                            conversation_id,
                        )
                        await db.rollback()

        done = ChatResponse(
            answer=result.answer,
            sources=result.sources,
            conversation_id=conversation_id,
            message_id=assistant_msg.id,
            no_evidence=result.no_evidence,
            provider_unavailable=result.provider_unavailable,
        )
        yield ChatStreamEvent("done", done.model_dump(mode="json"))

    async def _save_answer(
        self,
        db: AsyncSession,
        conversation_id: uuid.UUID,
        answer: str,
        sources: list[SourceCitation],
    ) -> Message:
        sources_json = [s.model_dump(mode="json") for s in sources]
        msg = await MessageRepository(db).create(
            conversation_id=conversation_id,
            role=MessageRole.assistant,
            content=answer,
            sources=sources_json if sources_json else None,
        )
        await ConversationRepository(db).touch(conversation_id)
        await db.commit()
        return msg

    async def get_conversation_response(
        self, conversation_id: uuid.UUID, db: AsyncSession
    ) -> ConversationResponse | None:
        conv_repo = ConversationRepository(db)
        conv = await conv_repo.get(conversation_id)
        if not conv:
            return None
        count = await conv_repo.get_message_count(conversation_id)
        return ConversationResponse(
            id=conv.id,
            title=conv.title,
            created_at=conv.created_at,
            updated_at=conv.updated_at,
            message_count=count,
        )
