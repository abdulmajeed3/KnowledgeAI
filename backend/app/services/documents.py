"""Document service — upload validation, storage, and processing pipeline."""

from __future__ import annotations

import logging
import os
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import aiofiles
from fastapi import UploadFile

from app.core.config import Settings
from app.models.document import DocumentStatus
from app.repositories.document import ChunkRepository, DocumentRepository
from app.services.chunking import TextChunker
from app.services.embeddings import EmbeddingService
from app.services.extraction import ExtractionService

logger = logging.getLogger(__name__)

# PDF magic bytes
_PDF_MAGIC = b"%PDF"

# Content-type to canonical mapping
_MIME_ALIASES: dict[str, str] = {
    "text/x-markdown": "text/markdown",
    "application/x-pdf": "application/pdf",
    "application/octet-stream": "",  # need to infer from extension
}

_EXTENSION_TO_MIME: dict[str, str] = {
    ".pdf": "application/pdf",
    ".txt": "text/plain",
    ".md": "text/markdown",
    ".markdown": "text/markdown",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


@dataclass
class ValidationResult:
    valid: bool
    error: str | None
    content_type: str | None
    extension: str | None


class DocumentService:
    def __init__(
        self,
        settings: Settings,
        embedding_service: EmbeddingService,
    ) -> None:
        self._settings = settings
        self._embedding_service = embedding_service
        self._extraction_service = ExtractionService()
        self._chunker = TextChunker(
            chunk_size=settings.chunk_size,
            chunk_overlap=settings.chunk_overlap,
        )

    def validate_upload(self, file: UploadFile, header_bytes: bytes) -> ValidationResult:
        """Validate file extension, size, and basic magic bytes."""
        original_filename = file.filename or ""
        extension = Path(original_filename).suffix.lower()

        if extension not in [f".{e}" for e in self._settings.allowed_extensions]:
            allowed = ", ".join(self._settings.allowed_extensions)
            return ValidationResult(
                valid=False,
                error=f"File extension '{extension}' is not supported. Allowed: {allowed}",
                content_type=None,
                extension=extension,
            )

        if file.size and file.size > self._settings.max_upload_bytes:
            return ValidationResult(
                valid=False,
                error=(
                    f"File size exceeds maximum allowed size of"
                    f" {self._settings.max_upload_size_mb} MB."
                ),
                content_type=None,
                extension=extension,
            )

        # Determine canonical content type
        content_type = file.content_type or ""
        content_type = _MIME_ALIASES.get(content_type, content_type)
        if not content_type:
            content_type = _EXTENSION_TO_MIME.get(extension, "application/octet-stream")

        # Validate PDF magic bytes
        if extension == ".pdf" and not header_bytes.startswith(_PDF_MAGIC):
            return ValidationResult(
                valid=False,
                error="File does not appear to be a valid PDF (magic bytes mismatch).",
                content_type=None,
                extension=extension,
            )

        return ValidationResult(
            valid=True, error=None, content_type=content_type, extension=extension
        )

    async def store_file(self, file: UploadFile, header_bytes: bytes) -> tuple[str, str, str]:
        """
        Save uploaded file to upload_dir using a UUID-based filename.
        Returns (safe_filename, storage_path, content_type).
        """
        original_filename = file.filename or "unknown"
        extension = Path(original_filename).suffix.lower()
        safe_filename = f"{uuid.uuid4().hex}{extension}"
        upload_dir = self._settings.get_upload_dir()
        storage_path = os.path.join(upload_dir, safe_filename)

        async with aiofiles.open(storage_path, "wb") as f:
            await f.write(header_bytes)
            while True:
                chunk = await file.read(65536)
                if not chunk:
                    break
                await f.write(chunk)

        content_type = _EXTENSION_TO_MIME.get(extension, "application/octet-stream")
        return safe_filename, storage_path, content_type

    async def process_document(
        self,
        document_id: uuid.UUID,
        db_factory: object,  # callable that returns AsyncSession
    ) -> None:
        """
        Background processing pipeline:
        1. Extract text
        2. Chunk text
        3. Generate embeddings (if available)
        4. Persist chunks
        5. Update document status
        """
        # Import here to avoid circular imports at module level
        from app.db.session import get_session_factory

        factory = get_session_factory()
        async with factory() as db:
            doc_repo = DocumentRepository(db)
            chunk_repo = ChunkRepository(db)

            try:
                doc = await doc_repo.get(document_id)
                if not doc:
                    logger.error("Document %s not found for processing", document_id)
                    return

                await doc_repo.update_status(document_id, DocumentStatus.processing)
                await db.commit()

                # Extract
                storage_path = Path(doc.storage_path)
                extracted = self._extraction_service.extract(storage_path, doc.content_type)

                # Chunk
                chunks = self._chunker.chunk(extracted.text)
                if not chunks:
                    raise ValueError("No chunks produced from document text.")

                # Embed
                embeddings = await self._embedding_service.embed_chunks(chunks)

                # Delete old chunks (safe retry)
                await chunk_repo.delete_by_document(document_id)

                # Persist
                chunk_dicts = []
                for i, (chunk, embedding) in enumerate(zip(chunks, embeddings, strict=False)):
                    chunk_dicts.append(
                        {
                            "document_id": document_id,
                            "chunk_index": i,
                            "content": chunk.content,
                            "embedding": embedding,
                            "page_number": chunk.page_number,
                            "char_start": chunk.char_start,
                            "char_end": chunk.char_end,
                        }
                    )
                await chunk_repo.create_many(chunk_dicts)

                await doc_repo.update_status(
                    document_id,
                    DocumentStatus.completed,
                    page_count=extracted.page_count,
                    word_count=extracted.word_count,
                    chunk_count=len(chunks),
                    processed_at=datetime.now(UTC),
                )
                await db.commit()
                logger.info(
                    "Document %s processed: %d chunks, %d words",
                    document_id,
                    len(chunks),
                    extracted.word_count,
                )

            except Exception as exc:
                await db.rollback()
                error_msg = str(exc)
                logger.warning("Document %s processing failed: %s", document_id, error_msg)
                try:
                    async with factory() as err_db:
                        err_repo = DocumentRepository(err_db)
                        await err_repo.update_status(
                            document_id,
                            DocumentStatus.failed,
                            error_message=error_msg[:1000],
                        )
                        await err_db.commit()
                except Exception as inner_exc:
                    logger.error(
                        "Could not update error status for document %s: %s",
                        document_id,
                        inner_exc,
                    )
