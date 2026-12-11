"""Tests for document upload, listing, and management endpoints."""

from __future__ import annotations

import io
from pathlib import Path

import pytest
from httpx import AsyncClient

from app.services.extraction import (
    ExtractionService,
    MarkdownExtractor,
    TXTExtractor,
)

# ─── Extraction unit tests ────────────────────────────────────────────────────


def test_txt_extractor_basic(tmp_path: Path) -> None:
    f = tmp_path / "test.txt"
    f.write_text("Hello world. This is a test.\n\nSecond paragraph.")
    extractor = TXTExtractor()
    result = extractor.extract(f)
    assert "Hello world" in result.text
    assert result.word_count > 0
    assert result.page_count is None


def test_txt_extractor_empty_file_raises(tmp_path: Path) -> None:
    f = tmp_path / "empty.txt"
    f.write_text("")
    with pytest.raises(ValueError, match="empty"):
        TXTExtractor().extract(f)


def test_markdown_extractor_strips_syntax(tmp_path: Path) -> None:
    f = tmp_path / "test.md"
    f.write_text("# Heading\n\nThis is **bold** text.\n\n- item one\n- item two")
    result = MarkdownExtractor().extract(f)
    assert "Heading" in result.text
    assert "bold" in result.text
    assert "**" not in result.text
    assert "#" not in result.text


def test_extraction_service_unsupported_type(tmp_path: Path) -> None:
    f = tmp_path / "file.xyz"
    f.write_text("content")
    with pytest.raises(ValueError, match="Unsupported"):
        ExtractionService().extract(f, "application/unknown")


def test_extraction_service_dispatches_by_extension(tmp_path: Path) -> None:
    f = tmp_path / "doc.txt"
    f.write_text("Some text content here for testing.")
    result = ExtractionService().extract(f, "application/octet-stream")
    assert "Some text" in result.text


# ─── Chunking unit tests are in test_rag.py ──────────────────────────────────


# ─── API tests ────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_list_documents_empty(client: AsyncClient) -> None:
    response = await client.get("/api/v1/documents")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 0
    assert data["items"] == []
    assert data["page"] == 1


@pytest.mark.asyncio
async def test_upload_txt_document(client: AsyncClient, tmp_path: Path) -> None:
    content = b"This is a sample document for testing upload functionality.\n\nIt contains multiple sentences."  # noqa: E501
    files = {"file": ("sample.txt", io.BytesIO(content), "text/plain")}
    response = await client.post("/api/v1/documents", files=files)
    assert response.status_code == 201
    data = response.json()
    assert data["original_filename"] == "sample.txt"
    assert data["status"] == "pending"
    assert "id" in data


@pytest.mark.asyncio
async def test_upload_md_document(client: AsyncClient) -> None:
    content = b"# Test\n\nMarkdown content for testing."
    files = {"file": ("test.md", io.BytesIO(content), "text/markdown")}
    response = await client.post("/api/v1/documents", files=files)
    assert response.status_code == 201
    data = response.json()
    assert data["original_filename"] == "test.md"


@pytest.mark.asyncio
async def test_upload_invalid_extension(client: AsyncClient) -> None:
    content = b"some content"
    files = {"file": ("file.xyz", io.BytesIO(content), "application/octet-stream")}
    response = await client.post("/api/v1/documents", files=files)
    assert response.status_code == 422
    data = response.json()
    assert "extension" in data["detail"].lower() or "not supported" in data["detail"].lower()


@pytest.mark.asyncio
async def test_upload_invalid_pdf_magic(client: AsyncClient) -> None:
    # File claims to be PDF but lacks %PDF magic bytes
    content = b"This is not a real PDF file at all."
    files = {"file": ("fake.pdf", io.BytesIO(content), "application/pdf")}
    response = await client.post("/api/v1/documents", files=files)
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_get_document_not_found(client: AsyncClient) -> None:
    import uuid

    response = await client.get(f"/api/v1/documents/{uuid.uuid4()}")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_document_lifecycle(client: AsyncClient) -> None:
    # Upload
    content = b"Test document lifecycle content. Multiple sentences here."
    files = {"file": ("lifecycle.txt", io.BytesIO(content), "text/plain")}
    upload_resp = await client.post("/api/v1/documents", files=files)
    assert upload_resp.status_code == 201
    doc_id = upload_resp.json()["id"]

    # List should contain the document
    list_resp = await client.get("/api/v1/documents")
    assert list_resp.status_code == 200
    ids = [d["id"] for d in list_resp.json()["items"]]
    assert doc_id in ids

    # Get by ID
    get_resp = await client.get(f"/api/v1/documents/{doc_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["id"] == doc_id

    # Delete
    del_resp = await client.delete(f"/api/v1/documents/{doc_id}")
    assert del_resp.status_code == 204

    # Verify gone
    get_after = await client.get(f"/api/v1/documents/{doc_id}")
    assert get_after.status_code == 404


@pytest.mark.asyncio
async def test_document_stats(client: AsyncClient) -> None:
    response = await client.get("/api/v1/documents/stats")
    assert response.status_code == 200
    data = response.json()
    assert "total" in data
    assert "completed" in data
    assert "failed" in data


@pytest.mark.asyncio
async def test_list_documents_pagination(client: AsyncClient) -> None:
    # Upload 3 documents
    for i in range(3):
        content = f"Document {i} content for pagination test.".encode()
        files = {"file": (f"doc{i}.txt", io.BytesIO(content), "text/plain")}
        await client.post("/api/v1/documents", files=files)

    resp1 = await client.get("/api/v1/documents?page=1&page_size=2")
    assert resp1.status_code == 200
    data1 = resp1.json()
    assert len(data1["items"]) <= 2
    assert data1["total"] >= 3
