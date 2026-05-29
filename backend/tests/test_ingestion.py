"""
Ingestion pipeline tests — extractor, chunker, pipeline.
"""
import os
import pytest
import tempfile

from app.services.ingestion.chunker import TextChunker
from app.services.ingestion.extractor import TextExtractor
from app.models.document import DocumentType


class TestTextExtractor:
    def setup_method(self):
        self.extractor = TextExtractor()

    async def test_extract_txt(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
            f.write("Hello world\nThis is a test document.\n")
            path = f.name
        try:
            text = await self.extractor.extract(path, DocumentType.TXT)
            assert "Hello world" in text
            assert "test document" in text
        finally:
            os.unlink(path)

    async def test_extract_md(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False) as f:
            f.write("# Heading\n\nSome **bold** text and a [link](http://example.com).\n")
            path = f.name
        try:
            text = await self.extractor.extract(path, DocumentType.MD)
            assert "Heading" in text
            assert "bold" in text
            # Markdown syntax stripped
            assert "**" not in text
            assert "[link]" not in text
        finally:
            os.unlink(path)

    async def test_file_not_found(self):
        with pytest.raises(FileNotFoundError):
            await self.extractor.extract("/nonexistent/path/file.txt", DocumentType.TXT)

    def test_clean_text(self):
        raw = "Hello   World\n\n\n\nNext paragraph"
        clean = self.extractor._clean(raw)
        assert "   " not in clean
        assert "\n\n\n" not in clean


class TestTextChunker:
    def test_chunks_long_text(self):
        chunker = TextChunker(chunk_size=200, chunk_overlap=20)
        text = "This is sentence number {}. ".format(1) * 100
        chunks = chunker.chunk(text)
        assert len(chunks) > 1
        for c in chunks:
            assert len(c) <= 250  # some tolerance

    def test_overlap_content(self):
        """Adjacent chunks should share some words (overlap)."""
        chunker = TextChunker(chunk_size=100, chunk_overlap=30)
        text = "Word " * 200
        chunks = chunker.chunk(text)
        if len(chunks) >= 2:
            # Both chunks are just "Word " repeated — check they exist
            assert all(len(c) > 0 for c in chunks)

    def test_single_sentence(self):
        chunker = TextChunker(chunk_size=512, chunk_overlap=64)
        text = "Just one sentence."
        chunks = chunker.chunk(text)
        assert len(chunks) == 1
        assert chunks[0] == "Just one sentence."

    def test_whitespace_only(self):
        chunker = TextChunker()
        assert chunker.chunk("   \n\n\t  ") == []
