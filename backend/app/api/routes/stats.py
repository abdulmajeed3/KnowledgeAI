"""Application statistics endpoint."""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import func, select

from app.api.dependencies import DbDep
from app.models.conversation import Conversation
from app.models.document import Document, DocumentStatus

router = APIRouter(tags=["stats"])


class AppStatsResponse(BaseModel):
    total_documents: int
    completed_documents: int
    pending_documents: int
    failed_documents: int
    total_conversations: int


@router.get("/stats", response_model=AppStatsResponse)
async def get_stats(db: DbDep) -> AppStatsResponse:
    doc_result = await db.execute(
        select(Document.status, func.count(Document.id)).group_by(Document.status)
    )
    counts: dict[str, int] = {s.value: 0 for s in DocumentStatus}
    total_docs = 0
    for status, count in doc_result.all():
        counts[str(status.value)] = count
        total_docs += count

    conv_result = await db.execute(select(func.count(Conversation.id)))
    total_convs: int = conv_result.scalar_one()

    return AppStatsResponse(
        total_documents=total_docs,
        completed_documents=counts.get("completed", 0),
        pending_documents=counts.get("pending", 0) + counts.get("processing", 0),
        failed_documents=counts.get("failed", 0),
        total_conversations=total_convs,
    )
