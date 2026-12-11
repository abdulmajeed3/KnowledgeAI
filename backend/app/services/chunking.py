"""Text chunking with configurable size and overlap."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass
class Chunk:
    content: str
    char_start: int
    char_end: int
    page_number: int | None = None


_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
_PARAGRAPH_SEP = re.compile(r"\n{2,}")


class TextChunker:
    """
    Splits text into overlapping chunks.

    Strategy:
    1. Split text on paragraph boundaries (double newlines).
    2. For paragraphs longer than chunk_size, split further on sentence boundaries.
    3. Assemble chunks up to chunk_size characters, then slide by (chunk_size - chunk_overlap).
    """

    def __init__(self, chunk_size: int = 512, chunk_overlap: int = 64) -> None:
        if chunk_overlap >= chunk_size:
            raise ValueError("chunk_overlap must be less than chunk_size")
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self._min_chunk_length = 20

    def chunk(self, text: str) -> list[Chunk]:
        """Split text into overlapping chunks and return them with character positions."""
        if not text or not text.strip():
            return []

        sentences = self._split_to_sentences(text)
        if not sentences:
            return []

        return self._assemble_chunks(sentences, text)

    def _split_to_sentences(self, text: str) -> list[tuple[str, int]]:
        """Return list of (sentence_text, char_offset_in_original)."""
        # First split into paragraphs, then split paragraphs into sentences
        sentences: list[tuple[str, int]] = []

        paragraphs = _PARAGRAPH_SEP.split(text)
        cursor = 0
        for para in paragraphs:
            if not para.strip():
                cursor += len(para) + 2  # account for separator
                continue

            para_start = text.find(para, cursor)
            if para_start == -1:
                para_start = cursor

            # Split paragraph into sentences
            parts = _SENTENCE_END.split(para)
            sent_cursor = para_start
            for part in parts:
                clean = part.strip()
                if clean:
                    offset = text.find(clean, sent_cursor)
                    if offset == -1:
                        offset = sent_cursor
                    sentences.append((clean, offset))
                    sent_cursor = offset + len(clean)

            cursor = para_start + len(para)

        return sentences

    def _assemble_chunks(self, sentences: list[tuple[str, int]], original_text: str) -> list[Chunk]:
        chunks: list[Chunk] = []
        current_parts: list[tuple[str, int]] = []
        current_len = 0

        for sent, offset in sentences:
            sent_len = len(sent)

            # If a single sentence exceeds chunk_size, hard-split it
            if sent_len > self.chunk_size:
                # Flush current buffer first
                if current_parts:
                    chunk = self._make_chunk(current_parts)
                    if chunk:
                        chunks.append(chunk)
                    current_parts = []
                    current_len = 0

                # Hard-split long sentence
                for sub_chunk in self._hard_split(sent, offset):
                    chunks.append(sub_chunk)
                continue

            # If adding this sentence exceeds chunk_size, emit current chunk and start overlap
            if current_len + sent_len + 1 > self.chunk_size and current_parts:
                chunk = self._make_chunk(current_parts)
                if chunk:
                    chunks.append(chunk)

                # Retain trailing sentences as overlap
                overlap_parts: list[tuple[str, int]] = []
                overlap_len = 0
                for s, o in reversed(current_parts):
                    if overlap_len + len(s) + 1 <= self.chunk_overlap:
                        overlap_parts.insert(0, (s, o))
                        overlap_len += len(s) + 1
                    else:
                        break
                current_parts = overlap_parts
                current_len = overlap_len

            current_parts.append((sent, offset))
            current_len += sent_len + 1

        # Emit remaining
        if current_parts:
            chunk = self._make_chunk(current_parts)
            if chunk:
                chunks.append(chunk)

        return [c for c in chunks if len(c.content) >= self._min_chunk_length]

    def _make_chunk(self, parts: list[tuple[str, int]]) -> Chunk | None:
        if not parts:
            return None
        content = " ".join(s for s, _ in parts).strip()
        if not content:
            return None
        char_start = parts[0][1]
        last_sent, last_offset = parts[-1]
        char_end = last_offset + len(last_sent)
        return Chunk(content=content, char_start=char_start, char_end=char_end)

    def _hard_split(self, text: str, base_offset: int) -> list[Chunk]:
        """Split a long sentence into fixed-size pieces."""
        chunks: list[Chunk] = []
        stride = self.chunk_size - self.chunk_overlap
        i = 0
        while i < len(text):
            piece = text[i : i + self.chunk_size].strip()
            if piece:
                chunks.append(
                    Chunk(
                        content=piece,
                        char_start=base_offset + i,
                        char_end=base_offset + i + len(piece),
                    )
                )
            i += stride
        return chunks
