"""
Hybrid retriever — RRF merge unit tests (no DB/vector store needed).
"""
import pytest
from app.services.retrieval.hybrid_retriever import HybridRetriever


class TestRRF:
    def setup_method(self):
        self.retriever = HybridRetriever()

    def test_rrf_semantic_only(self):
        semantic = [
            {"vector_id": "v1", "score": 0.9},
            {"vector_id": "v2", "score": 0.7},
            {"vector_id": "v3", "score": 0.5},
        ]
        merged = self.retriever._rrf(semantic, [], alpha=1.0)
        vids = [m["vector_id"] for m in merged]
        assert vids[0] == "v1"  # highest semantic rank first
        # Only semantic scores contribute
        for m in merged:
            assert m["rrf_score"] > 0

    def test_rrf_bm25_only(self):
        bm25 = [("v1", 3.5), ("v2", 2.1), ("v3", 0.8)]
        merged = self.retriever._rrf([], bm25, alpha=0.0)
        assert merged[0]["vector_id"] == "v1"

    def test_rrf_both_boosts_overlap(self):
        """A doc appearing in both rankings should score higher than one in only one."""
        semantic = [{"vector_id": "v1", "score": 0.9}, {"vector_id": "v2", "score": 0.7}]
        bm25 = [("v1", 3.5), ("v3", 2.0)]  # v1 in both, v3 only in bm25
        merged = self.retriever._rrf(semantic, bm25, alpha=0.5)
        scores = {m["vector_id"]: m["rrf_score"] for m in merged}
        # v1 appears in both — should outscore v3 (bm25 only) and v2 (semantic only)
        assert scores["v1"] > scores.get("v3", 0)
        assert scores["v1"] > scores.get("v2", 0)

    def test_rrf_empty_inputs(self):
        assert self.retriever._rrf([], [], alpha=0.5) == []

    def test_rrf_deduplication(self):
        """Same vector_id appearing in both lists should be merged, not duplicated."""
        semantic = [{"vector_id": "v1", "score": 0.9}]
        bm25 = [("v1", 5.0)]
        merged = self.retriever._rrf(semantic, bm25, alpha=0.5)
        assert len(merged) == 1
        assert merged[0]["vector_id"] == "v1"
        assert merged[0]["semantic_score"] == 0.9
        assert merged[0]["bm25_score"] == 5.0
