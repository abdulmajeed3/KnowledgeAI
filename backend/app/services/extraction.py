"""Text extraction from uploaded documents."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)


@dataclass
class ExtractedContent:
    text: str
    page_count: int | None
    word_count: int


class PDFExtractor:
    """Extract text from PDF files using pypdf."""

    def extract(self, path: Path) -> ExtractedContent:
        try:
            import pypdf  # lazy import to keep startup fast
        except ImportError as exc:
            raise RuntimeError("pypdf is required for PDF extraction: pip install pypdf") from exc

        pages_text: list[str] = []
        try:
            reader = pypdf.PdfReader(str(path))
            if reader.is_encrypted:
                raise ValueError("Encrypted PDFs are not supported.")

            for page in reader.pages:
                extracted = page.extract_text() or ""
                pages_text.append(extracted)
        except pypdf.errors.PdfReadError as exc:
            raise ValueError(f"Cannot read PDF file: {exc}") from exc

        full_text = "\n\n".join(p for p in pages_text if p.strip())
        if not full_text.strip():
            raise ValueError(
                "No text could be extracted from this PDF. "
                "It may be a scanned or image-only document. "
                "OCR is not currently supported."
            )

        word_count = len(full_text.split())
        return ExtractedContent(
            text=full_text,
            page_count=len(reader.pages),
            word_count=word_count,
        )


class TXTExtractor:
    """Extract text from plain text files."""

    _ENCODINGS = ("utf-8", "utf-8-sig", "latin-1", "cp1252")

    def extract(self, path: Path) -> ExtractedContent:
        text: str | None = None
        for enc in self._ENCODINGS:
            try:
                text = path.read_text(encoding=enc)
                break
            except (UnicodeDecodeError, LookupError):
                continue

        if text is None:
            raise ValueError("Cannot decode text file — unsupported encoding.")

        if not text.strip():
            raise ValueError("Text file is empty.")

        return ExtractedContent(
            text=text,
            page_count=None,
            word_count=len(text.split()),
        )


class MarkdownExtractor:
    """Extract plain text from Markdown files (strips syntax)."""

    # Very simple Markdown stripping — removes common syntax without a full parser
    _PATTERNS = [  # noqa: RUF012
        (re.compile(r"^#{1,6}\s+", re.MULTILINE), ""),  # headers
        (re.compile(r"\*\*(.+?)\*\*"), r"\1"),  # bold
        (re.compile(r"\*(.+?)\*"), r"\1"),  # italic
        (re.compile(r"__(.+?)__"), r"\1"),  # bold underscore
        (re.compile(r"_(.+?)_"), r"\1"),  # italic underscore
        (re.compile(r"`{3}.*?`{3}", re.DOTALL), ""),  # fenced code blocks
        (re.compile(r"`(.+?)`"), r"\1"),  # inline code
        (re.compile(r"!\[.*?\]\(.*?\)"), ""),  # images
        (re.compile(r"\[(.+?)\]\(.*?\)"), r"\1"),  # links
        (re.compile(r"^[-*+]\s+", re.MULTILINE), ""),  # list bullets
        (re.compile(r"^\d+\.\s+", re.MULTILINE), ""),  # numbered lists
        (re.compile(r"^>\s+", re.MULTILINE), ""),  # blockquotes
        (re.compile(r"^-{3,}$", re.MULTILINE), ""),  # horizontal rules
        (re.compile(r"\n{3,}"), "\n\n"),  # excess newlines
    ]

    def extract(self, path: Path) -> ExtractedContent:
        raw = TXTExtractor().extract(path)
        text = raw.text
        for pattern, replacement in self._PATTERNS:
            text = pattern.sub(replacement, text)
        text = text.strip()
        if not text:
            raise ValueError("Markdown file produced no extractable text.")
        return ExtractedContent(
            text=text,
            page_count=None,
            word_count=len(text.split()),
        )


class DOCXExtractor:
    """Extract text from .docx files using python-docx."""

    def extract(self, path: Path) -> ExtractedContent:
        try:
            import docx  # lazy import
        except ImportError as exc:
            raise RuntimeError(
                "python-docx is required for DOCX extraction: pip install python-docx"
            ) from exc

        try:
            doc = docx.Document(str(path))
        except Exception as exc:
            raise ValueError(f"Cannot open DOCX file: {exc}") from exc

        paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    if cell.text.strip():
                        paragraphs.append(cell.text.strip())

        text = "\n\n".join(paragraphs)
        if not text.strip():
            raise ValueError("DOCX file contains no extractable text.")

        return ExtractedContent(
            text=text,
            page_count=None,
            word_count=len(text.split()),
        )


_EXTENSION_MAP: dict[str, type] = {
    ".pdf": PDFExtractor,
    ".txt": TXTExtractor,
    ".md": MarkdownExtractor,
    ".markdown": MarkdownExtractor,
    ".docx": DOCXExtractor,
}

_MIME_MAP: dict[str, type] = {
    "application/pdf": PDFExtractor,
    "text/plain": TXTExtractor,
    "text/markdown": MarkdownExtractor,
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": DOCXExtractor,
}


class ExtractionService:
    """Dispatch to the correct extractor based on file extension or MIME type."""

    def extract(self, path: Path, content_type: str) -> ExtractedContent:
        extractor_cls = _MIME_MAP.get(content_type) or _EXTENSION_MAP.get(path.suffix.lower())
        if extractor_cls is None:
            raise ValueError(
                f"Unsupported file type '{content_type}' (extension '{path.suffix}'). "
                f"Supported types: PDF, TXT, Markdown, DOCX."
            )
        extractor = extractor_cls()
        logger.debug("Extracting text from %s using %s", path.name, extractor_cls.__name__)
        extracted: ExtractedContent = extractor.extract(path)
        return extracted
