"""Document and DocumentChunk repository — all database operations."""

from __future__ import annotations

import builtins
import math
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, cast

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.engine import CursorResult
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.document import Document, DocumentChunk, DocumentStatus


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=False))
    mag_a = math.sqrt(sum(x * x for x in a))
    mag_b = math.sqrt(sum(x * x for x in b))
    if mag_a == 0 or mag_b == 0:
        return 0.0
    return dot / (mag_a * mag_b)


@dataclass
class VectorSearchResult:
    chunk: DocumentChunk
    document_name: str
    score: float


@dataclass
class DocumentStats:
    total: int
    pending: int
    processing: int
    completed: int
    failed: int


class DocumentRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create(
        self,
        *,
        filename: str,
        original_filename: str,
        content_type: str,
        file_size: int,
        storage_path: str,
    ) -> Document:
        doc = Document(
            id=uuid.uuid4(),
            filename=filename,
            original_filename=original_filename,
            content_type=content_type,
            file_size=file_size,
            storage_path=storage_path,
            status=DocumentStatus.pending,
        )
        self.db.add(doc)
        await self.db.flush()
        await self.db.refresh(doc)
        return doc

    async def get(self, document_id: uuid.UUID) -> Document | None:
        result = await self.db.execute(select(Document).where(Document.id == document_id))
        return result.scalar_one_or_none()

    async def list(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
        search: str | None = None,
        status: DocumentStatus | None = None,
    ) -> tuple[builtins.list[Document], int]:
        query = select(Document)
        count_query = select(func.count(Document.id))

        if search:
            pattern = f"%{search}%"
            query = query.where(Document.original_filename.ilike(pattern))
            count_query = count_query.where(Document.original_filename.ilike(pattern))

        if status:
            query = query.where(Document.status == status)
            count_query = count_query.where(Document.status == status)

        total_result = await self.db.execute(count_query)
        total = total_result.scalar_one()

        offset = (page - 1) * page_size
        query = query.order_by(Document.created_at.desc()).offset(offset).limit(page_size)
        result = await self.db.execute(query)
        return list(result.scalars().all()), total

    async def update_status(
        self,
        document_id: uuid.UUID,
        status: DocumentStatus,
        *,
        error_message: str | None = None,
        page_count: int | None = None,
        word_count: int | None = None,
        chunk_count: int | None = None,
        processed_at: datetime | None = None,
    ) -> Document | None:
        values: dict[str, Any] = {
            "status": status,
            "updated_at": datetime.now(UTC),
        }
        if error_message is not None:
            values["error_message"] = error_message
        if page_count is not None:
            values["page_count"] = page_count
        if word_count is not None:
            values["word_count"] = word_count
        if chunk_count is not None:
            values["chunk_count"] = chunk_count
        if processed_at is not None:
            values["processed_at"] = processed_at

        await self.db.execute(update(Document).where(Document.id == document_id).values(**values))
        return await self.get(document_id)

    async def delete(self, document_id: uuid.UUID) -> bool:
        result = await self.db.execute(delete(Document).where(Document.id == document_id))
        return cast("CursorResult[Any]", result).rowcount > 0

    async def get_stats(self) -> DocumentStats:
        result = await self.db.execute(
            select(Document.status, func.count(Document.id)).group_by(Document.status)
        )
        rows = result.all()
        counts: dict[str, int] = {str(status.value): 0 for status in DocumentStatus}
        total = 0
        for status, count in rows:
            counts[str(status.value)] = count
            total += count
        return DocumentStats(
            total=total,
            pending=counts.get("pending", 0),
            processing=counts.get("processing", 0),
            completed=counts.get("completed", 0),
            failed=counts.get("failed", 0),
        )

    async def get_recent(self, limit: int = 5) -> builtins.list[Document]:
        result = await self.db.execute(
            select(Document).order_by(Document.created_at.desc()).limit(limit)
        )
        return list(result.scalars().all())


class ChunkRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create_many(
        self, chunks: builtins.list[dict[str, Any]]
    ) -> builtins.list[DocumentChunk]:
        """Bulk-insert chunks. Each dict must have: document_id, chunk_index, content,
        embedding (optional), page_number (optional), char_start, char_end."""
        objects = [
            DocumentChunk(
                id=uuid.uuid4(),
                document_id=c["document_id"],
                chunk_index=c["chunk_index"],
                content=c["content"],
                embedding=c.get("embedding"),
                page_number=c.get("page_number"),
                char_start=c.get("char_start"),
                char_end=c.get("char_end"),
            )
            for c in chunks
        ]
        self.db.add_all(objects)
        await self.db.flush()
        return objects

    async def delete_by_document(self, document_id: uuid.UUID) -> int:
        result = await self.db.execute(
            delete(DocumentChunk).where(DocumentChunk.document_id == document_id)
        )
        return cast("CursorResult[Any]", result).rowcount

    async def list_by_document(self, document_id: uuid.UUID) -> builtins.list[DocumentChunk]:
        result = await self.db.execute(
            select(DocumentChunk)
            .where(DocumentChunk.document_id == document_id)
            .order_by(DocumentChunk.chunk_index)
        )
        return list(result.scalars().all())

    async def vector_search(
        self,
        embedding: builtins.list[float],
        *,
        top_k: int = 5,
        score_threshold: float = 0.3,
    ) -> builtins.list[VectorSearchResult]:
        """Cosine similarity search computed in Python (no pgvector required)."""
        stmt = (
            select(DocumentChunk, Document.original_filename)
            .join(Document, Document.id == DocumentChunk.document_id)
            .where(
                DocumentChunk.embedding.isnot(None),
                Document.status == DocumentStatus.completed,
            )
        )
        result = await self.db.execute(stmt)
        rows = result.all()

        scored: builtins.list[VectorSearchResult] = []
        for chunk, doc_name in rows:
            if not chunk.embedding:
                continue
            score = _cosine_similarity(embedding, chunk.embedding)
            if score >= score_threshold:
                scored.append(VectorSearchResult(chunk=chunk, document_name=doc_name, score=score))

        scored.sort(key=lambda r: r.score, reverse=True)
        return scored[:top_k]

    async def keyword_search(
        self,
        query: str,
        *,
        top_k: int = 5,
    ) -> builtins.list[VectorSearchResult]:
        """Full-text keyword search — matches any meaningful word from the query."""
        # Extract words of 4+ chars, skip common stop words
        _STOP = {  # noqa: N806
            "what",
            "this",
            "that",
            "with",
            "from",
            "have",
            "they",
            "their",
            "there",
            "about",
            "which",
            "will",
            "been",
            "were",
            "your",
            "when",
            "where",
            "does",
            "please",
            "make",
            "sure",
        }
        words = [
            w.lower().strip("?.,!\"'")
            for w in query.split()
            if len(w) >= 4 and w.lower().strip("?.,!\"'") not in _STOP
        ]
        if not words:
            # Fallback: use whole query
            words = [query]

        conditions = [DocumentChunk.content.ilike(f"%{w}%") for w in words]
        stmt = (
            select(DocumentChunk, Document.original_filename)
            .join(Document, Document.id == DocumentChunk.document_id)
            .where(
                or_(*conditions),
                Document.status == DocumentStatus.completed,
            )
            .limit(top_k)
        )
        result = await self.db.execute(stmt)
        rows = result.all()
        return [
            VectorSearchResult(chunk=chunk, document_name=doc_name, score=1.0)
            for chunk, doc_name in rows
        ]
