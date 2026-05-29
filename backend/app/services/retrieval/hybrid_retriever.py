import logging
from dataclasses import dataclass
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import settings
from app.models.document import DocumentChunk
from app.services.retrieval.bm25_engine import BM25Engine
from app.services.retrieval.embedder import EmbeddingService
from app.services.retrieval.vector_store import VectorStoreService

logger = logging.getLogger(__name__)
RRF_K = 60


@dataclass
class RetrievedChunk:
    document_id: int
    document_title: str
    chunk_index: int
    content: str
    vector_id: str
    semantic_score: float = 0.0
    bm25_score: float = 0.0
    rrf_score: float = 0.0


class HybridRetriever:
    def __init__(self):
        self.embedder = EmbeddingService()
        self.vector_store = VectorStoreService()
        self.bm25 = BM25Engine()

    async def retrieve(self, query: str, user_id: int, db: AsyncSession,
                       top_k: int | None = None, document_ids: list[int] | None = None,
                       alpha: float | None = None) -> list[RetrievedChunk]:
        top_k = top_k or settings.top_k_final
        alpha = alpha if alpha is not None else settings.hybrid_alpha

        all_chunks = await self._load_chunks(db, user_id, document_ids)
        if not all_chunks:
            return []

        # 1. Semantic search
        semantic = []
        if alpha > 0.0:
            q_emb = await self.embedder.embed(query)
            semantic = await self.vector_store.search(q_emb, user_id, settings.top_k_semantic, document_ids)

        # 2. BM25 search
        bm25_results = []
        if alpha < 1.0:
            corpus = [c.content for c in all_chunks]
            vids = [c.vector_id for c in all_chunks]
            bm25_results = self.bm25.search(query, corpus, vids, settings.top_k_bm25)

        # 3. RRF merge
        merged = self._rrf(semantic, bm25_results, alpha)
        return await self._hydrate(merged[:top_k], all_chunks)

    async def _load_chunks(self, db, user_id, document_ids):
        stmt = select(DocumentChunk).where(DocumentChunk.user_id == user_id)
        if document_ids:
            stmt = stmt.where(DocumentChunk.document_id.in_(document_ids))
        return list((await db.execute(stmt)).scalars().all())

    def _rrf(self, semantic, bm25_results, alpha):
        scores: dict[str, dict] = {}
        for rank, item in enumerate(semantic):
            vid = item["vector_id"]
            if vid not in scores:
                scores[vid] = {**item, "rrf_score": 0.0, "semantic_score": 0.0, "bm25_score": 0.0}
            scores[vid]["semantic_score"] = item["score"]
            scores[vid]["rrf_score"] += alpha * (1.0 / (rank + RRF_K))
        for rank, (vid, bscore) in enumerate(bm25_results):
            if vid not in scores:
                scores[vid] = {"vector_id": vid, "rrf_score": 0.0, "semantic_score": 0.0, "bm25_score": 0.0}
            scores[vid]["bm25_score"] = bscore
            scores[vid]["rrf_score"] += (1 - alpha) * (1.0 / (rank + RRF_K))
        return sorted(scores.values(), key=lambda x: x["rrf_score"], reverse=True)

    async def _hydrate(self, merged, all_chunks):
        vid_map = {c.vector_id: c for c in all_chunks if c.vector_id}
        results = []
        for item in merged:
            chunk = vid_map.get(item.get("vector_id", ""))
            if not chunk:
                continue
            title = (chunk.chunk_metadata or {}).get("doc_title", "Unknown")
            results.append(RetrievedChunk(
                document_id=chunk.document_id, document_title=title,
                chunk_index=chunk.chunk_index, content=chunk.content,
                vector_id=item["vector_id"], semantic_score=item.get("semantic_score", 0.0),
                bm25_score=item.get("bm25_score", 0.0), rrf_score=item.get("rrf_score", 0.0),
            ))
        return results
