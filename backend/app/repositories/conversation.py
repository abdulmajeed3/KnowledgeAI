"""Conversation and Message repository."""

from __future__ import annotations

import builtins
import uuid
from datetime import UTC, datetime
from typing import Any, cast

from sqlalchemy import delete, func, select, update
from sqlalchemy.engine import CursorResult
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.conversation import Conversation, Message, MessageRole


class ConversationRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create(self, title: str = "New Conversation") -> Conversation:
        conv = Conversation(id=uuid.uuid4(), title=title)
        self.db.add(conv)
        await self.db.flush()
        await self.db.refresh(conv)
        return conv

    async def get(self, conversation_id: uuid.UUID) -> Conversation | None:
        result = await self.db.execute(
            select(Conversation).where(Conversation.id == conversation_id)
        )
        return result.scalar_one_or_none()

    async def get_with_messages(self, conversation_id: uuid.UUID) -> Conversation | None:
        result = await self.db.execute(
            select(Conversation)
            .options(selectinload(Conversation.messages))
            .where(Conversation.id == conversation_id)
        )
        return result.scalar_one_or_none()

    async def list(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[builtins.list[tuple[Conversation, int]], int]:
        count_result = await self.db.execute(select(func.count(Conversation.id)))
        total = count_result.scalar_one()

        offset = (page - 1) * page_size
        result = await self.db.execute(
            select(
                Conversation,
                select(func.count(Message.id))
                .where(Message.conversation_id == Conversation.id)
                .correlate(Conversation)
                .scalar_subquery()
                .label("message_count"),
            )
            .order_by(Conversation.updated_at.desc())
            .offset(offset)
            .limit(page_size)
        )
        rows = result.all()
        return [(conv, count) for conv, count in rows], total

    async def update_title(self, conversation_id: uuid.UUID, title: str) -> Conversation | None:
        await self.db.execute(
            update(Conversation)
            .where(Conversation.id == conversation_id)
            .values(title=title, updated_at=datetime.now(UTC))
        )
        return await self.get(conversation_id)

    async def touch(self, conversation_id: uuid.UUID) -> None:
        """Update updated_at to reflect recent activity."""
        await self.db.execute(
            update(Conversation)
            .where(Conversation.id == conversation_id)
            .values(updated_at=datetime.now(UTC))
        )

    async def delete(self, conversation_id: uuid.UUID) -> bool:
        result = await self.db.execute(
            delete(Conversation).where(Conversation.id == conversation_id)
        )
        return cast("CursorResult[Any]", result).rowcount > 0

    async def get_recent(self, limit: int = 5) -> builtins.list[Conversation]:
        result = await self.db.execute(
            select(Conversation).order_by(Conversation.updated_at.desc()).limit(limit)
        )
        return list(result.scalars().all())

    async def get_message_count(self, conversation_id: uuid.UUID) -> int:
        result = await self.db.execute(
            select(func.count(Message.id)).where(Message.conversation_id == conversation_id)
        )
        return result.scalar_one()


class MessageRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create(
        self,
        *,
        conversation_id: uuid.UUID,
        role: MessageRole,
        content: str,
        sources: builtins.list[dict[str, Any]] | None = None,
    ) -> Message:
        msg = Message(
            id=uuid.uuid4(),
            conversation_id=conversation_id,
            role=role,
            content=content,
            sources=sources,
        )
        self.db.add(msg)
        await self.db.flush()
        await self.db.refresh(msg)
        return msg

    async def list_by_conversation(
        self,
        conversation_id: uuid.UUID,
        *,
        limit: int = 100,
    ) -> builtins.list[Message]:
        result = await self.db.execute(
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at.asc())
            .limit(limit)
        )
        return list(result.scalars().all())
