"""
Unit tests — BM25 engine and chunker.
Run: pytest tests/ -v
"""
import pytest
from app.services.retrieval.bm25_engine import BM25Engine
from app.services.ingestion.chunker import TextChunker


class TestBM25Engine:
    def setup_method(self):
        self.engine = BM25Engine()

    def test_basic_search(self):
        corpus = [
            "FastAPI is a modern web framework for Python",
            "PostgreSQL is a powerful relational database",
            "Redis is an in-memory key-value store",
        ]
        vids = ["v1", "v2", "v3"]
        results = self.engine.search("Python web framework", corpus, vids, top_k=2)
        assert len(results) > 0
        assert results[0][0] == "v1"  # FastAPI doc should rank first

    def test_empty_query(self):
        corpus = ["some text"]
        results = self.engine.search("", corpus, ["v1"])
        assert results == []

    def test_no_match(self):
        corpus = ["dogs cats pets"]
        results = self.engine.search("quantum physics", corpus, ["v1"])
        assert results == []

    def test_tokenizer(self):
        tokens = self.engine.tokenize("Hello, World! This is a TEST.")
        assert "hello" in tokens
        assert "world" in tokens
        # stopwords removed
        assert "is" not in tokens
        assert "a" not in tokens


class TestTextChunker:
    def setup_method(self):
        self.chunker = TextChunker(chunk_size=100, chunk_overlap=20)

    def test_chunks_nonempty(self):
        text = "This is a test document. " * 50
        chunks = self.chunker.chunk(text)
        assert len(chunks) > 1
        assert all(len(c) > 0 for c in chunks)

    def test_empty_input(self):
        assert self.chunker.chunk("") == []
        assert self.chunker.chunk("   ") == []

    def test_short_text_single_chunk(self):
        text = "Short text."
        chunks = self.chunker.chunk(text)
        assert len(chunks) == 1
        assert chunks[0] == "Short text."
