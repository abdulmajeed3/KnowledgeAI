"""Pydantic schemas for document endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel

from app.models.document import DocumentStatus


class DocumentResponse(BaseModel):
    id: uuid.UUID
    original_filename: str
    content_type: str
    file_size: int
    status: DocumentStatus
    error_message: str | None = None
    page_count: int | None = None
    word_count: int | None = None
    chunk_count: int
    processed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class DocumentListResponse(BaseModel):
    items: list[DocumentResponse]
    total: int
    page: int
    page_size: int
    pages: int


class DocumentUploadResponse(BaseModel):
    id: uuid.UUID
    original_filename: str
    content_type: str
    file_size: int
    status: DocumentStatus
    message: str


class DocumentProcessingStatus(BaseModel):
    id: uuid.UUID
    status: DocumentStatus
    error_message: str | None = None
    chunk_count: int
    processed_at: datetime | None = None


class ChunkResponse(BaseModel):
    id: uuid.UUID
    chunk_index: int
    content: str
    page_number: int | None = None
    char_start: int | None = None
    char_end: int | None = None
    has_embedding: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class DocumentStatsResponse(BaseModel):
    total: int
    pending: int
    processing: int
    completed: int
    failed: int


class RetryResponse(BaseModel):
    id: uuid.UUID
    status: DocumentStatus
    message: str


class FileTypeInfo(BaseModel):
    extension: str
    mime_type: str
    description: str


class SupportedFormatsResponse(BaseModel):
    formats: list[FileTypeInfo]
    max_size_mb: int
