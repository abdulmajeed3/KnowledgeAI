"""Document management endpoints."""

from __future__ import annotations

import logging
import math
import uuid

from fastapi import APIRouter, BackgroundTasks, File, HTTPException, Query, UploadFile

from app.api.dependencies import DbDep, DocServiceDep, PaginationDep, SettingsDep
from app.models.document import DocumentStatus
from app.repositories.document import ChunkRepository, DocumentRepository
from app.schemas.document import (
    ChunkResponse,
    DocumentListResponse,
    DocumentResponse,
    DocumentStatsResponse,
    DocumentUploadResponse,
    RetryResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/documents", tags=["documents"])

_HEADER_READ_BYTES = 8


@router.post(
    "",
    response_model=DocumentUploadResponse,
    status_code=201,
    summary="Upload a document",
)
async def upload_document(
    background_tasks: BackgroundTasks,
    db: DbDep,
    doc_service: DocServiceDep,
    settings: SettingsDep,
    file: UploadFile = File(...),
) -> DocumentUploadResponse:
    # Read magic bytes without consuming the entire stream
    header_bytes = await file.read(_HEADER_READ_BYTES)

    validation = doc_service.validate_upload(file, header_bytes)
    if not validation.valid:
        raise HTTPException(status_code=422, detail=validation.error)

    safe_filename, storage_path, content_type = await doc_service.store_file(file, header_bytes)

    # Measure file size from disk after write
    import os

    file_size = os.path.getsize(storage_path)

    doc_repo = DocumentRepository(db)
    doc = await doc_repo.create(
        filename=safe_filename,
        original_filename=file.filename or "unknown",
        content_type=content_type,
        file_size=file_size,
        storage_path=storage_path,
    )
    await db.commit()
    await db.refresh(doc)

    background_tasks.add_task(
        doc_service.process_document,
        doc.id,
        None,
    )

    return DocumentUploadResponse(
        id=doc.id,
        original_filename=doc.original_filename,
        content_type=doc.content_type,
        file_size=doc.file_size,
        status=doc.status,
        message="Document uploaded successfully and queued for processing.",
    )


@router.get("", response_model=DocumentListResponse, summary="List documents")
async def list_documents(
    db: DbDep,
    pagination: PaginationDep,
    search: str | None = Query(default=None, max_length=200),
    status: DocumentStatus | None = Query(default=None),
) -> DocumentListResponse:
    doc_repo = DocumentRepository(db)
    items, total = await doc_repo.list(
        page=pagination.page,
        page_size=pagination.page_size,
        search=search,
        status=status,
    )
    pages = math.ceil(total / pagination.page_size) if total > 0 else 1
    return DocumentListResponse(
        items=[DocumentResponse.model_validate(d) for d in items],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        pages=pages,
    )


@router.get("/stats", response_model=DocumentStatsResponse, summary="Document statistics")
async def document_stats(db: DbDep) -> DocumentStatsResponse:
    doc_repo = DocumentRepository(db)
    stats = await doc_repo.get_stats()
    return DocumentStatsResponse(
        total=stats.total,
        pending=stats.pending,
        processing=stats.processing,
        completed=stats.completed,
        failed=stats.failed,
    )


@router.get("/{document_id}", response_model=DocumentResponse, summary="Get document details")
async def get_document(document_id: uuid.UUID, db: DbDep) -> DocumentResponse:
    doc_repo = DocumentRepository(db)
    doc = await doc_repo.get(document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    return DocumentResponse.model_validate(doc)


@router.delete("/{document_id}", status_code=204, summary="Delete a document")
async def delete_document(document_id: uuid.UUID, db: DbDep) -> None:
    doc_repo = DocumentRepository(db)
    doc = await doc_repo.get(document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")

    # Remove file from disk (best-effort)
    import os

    try:
        if os.path.exists(doc.storage_path):
            os.remove(doc.storage_path)
    except OSError as exc:
        logger.warning("Could not remove file %s: %s", doc.storage_path, exc)

    deleted = await doc_repo.delete(document_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Document not found.")


@router.post(
    "/{document_id}/retry",
    response_model=RetryResponse,
    summary="Retry processing a failed document",
)
async def retry_document(
    document_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    db: DbDep,
    doc_service: DocServiceDep,
) -> RetryResponse:
    doc_repo = DocumentRepository(db)
    doc = await doc_repo.get(document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    if doc.status not in (DocumentStatus.failed, DocumentStatus.pending):
        raise HTTPException(
            status_code=409,
            detail=f"Cannot retry document with status '{doc.status.value}'.",
        )

    await doc_repo.update_status(document_id, DocumentStatus.pending, error_message=None)
    await db.commit()

    background_tasks.add_task(doc_service.process_document, document_id, None)

    return RetryResponse(
        id=document_id,
        status=DocumentStatus.pending,
        message="Document requeued for processing.",
    )


@router.get(
    "/{document_id}/chunks",
    response_model=list[ChunkResponse],
    summary="List document chunks (debug)",
)
async def list_chunks(document_id: uuid.UUID, db: DbDep) -> list[ChunkResponse]:
    doc_repo = DocumentRepository(db)
    doc = await doc_repo.get(document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")

    chunk_repo = ChunkRepository(db)
    chunks = await chunk_repo.list_by_document(document_id)
    return [
        ChunkResponse(
            id=c.id,
            chunk_index=c.chunk_index,
            content=c.content,
            page_number=c.page_number,
            char_start=c.char_start,
            char_end=c.char_end,
            has_embedding=c.embedding is not None,
            created_at=c.created_at,
        )
        for c in chunks
    ]
