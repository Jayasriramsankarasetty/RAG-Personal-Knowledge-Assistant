import json, time, logging
from typing import AsyncIterator
from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.dependencies import get_current_active_user, get_db
from app.schemas.document import QueryRequest, QueryResponse, SourceChunk
from app.services.llm.llm_service import LLMService
from app.services.retrieval.hybrid_retriever import HybridRetriever

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/query", tags=["Query"])
retriever = HybridRetriever()
llm = LLMService()


@router.post("/stream")
async def query_stream(
    req: QueryRequest,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_active_user),
):
    async def generate() -> AsyncIterator[str]:
        try:
            chunks = await retriever.retrieve(
                req.query, current_user.id, db, req.top_k, req.document_ids, req.hybrid_alpha
            )
            if chunks:
                yield _sse({"type": "sources", "sources": [
                    {"document_id": c.document_id, "document_title": c.document_title,
                     "chunk_index": c.chunk_index,
                     "content": c.content[:300] + ("..." if len(c.content) > 300 else ""),
                     "relevance_score": round(c.rrf_score, 4)} for c in chunks
                ]})
                async for token in llm.stream_answer(req.query, chunks):
                    yield _sse({"type": "token", "content": token})
            else:
                yield _sse({"type": "info", "message": "No documents found. Providing general answer..."})
                async for token in llm.stream_answer(req.query, []):
                    yield _sse({"type": "token", "content": token})
            yield _sse({"type": "done"})
        except Exception as e:
            logger.error(f"Stream error: {e}", exc_info=True)
            yield _sse({"type": "error", "message": str(e)})

    return StreamingResponse(generate(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.post("", response_model=QueryResponse)
async def query(
    req: QueryRequest,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_active_user),
):
    from fastapi import HTTPException
    t0 = int(time.time() * 1000)
    chunks = await retriever.retrieve(req.query, current_user.id, db, req.top_k, req.document_ids, req.hybrid_alpha)
    answer = await llm.answer(req.query, chunks if chunks else [])
    return QueryResponse(
        query=req.query, answer=answer,
        sources=[SourceChunk(document_id=c.document_id, document_title=c.document_title,
                             chunk_index=c.chunk_index, content=c.content,
                             relevance_score=round(c.rrf_score, 4)) for c in chunks] if chunks else [],
        model_used=llm.model, processing_time_ms=int(time.time() * 1000) - t0,
    )


@router.post("/demo", response_model=QueryResponse, tags=["Demo"])
async def query_demo(req: QueryRequest):
    """Unauthenticated demo endpoint that uses the configured LLM provider.
    Useful for local demos when authentication or DB is not available.
    """
    t0 = int(time.time() * 1000)
    # call LLMService directly without retrieval/auth
    answer = await llm.answer(req.query, [])
    return QueryResponse(query=req.query, answer=answer, sources=[], model_used=llm.model,
                         processing_time_ms=int(time.time() * 1000) - t0)


def _sse(data: dict) -> str:
    return f"data: {json.dumps(data)}\n\n"
