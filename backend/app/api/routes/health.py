"""
Health and stats endpoints.
GET /health          — public liveness check
GET /api/stats       — authenticated user stats
"""
import os
from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_active_user, get_db
from app.models.document import Document, DocumentChunk, DocumentStatus

router = APIRouter(tags=["System"])


@router.get("/health")
async def health():
    return {"status": "ok", "version": "1.0.0"}


@router.get("/api/stats")
async def user_stats(
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_active_user),
):
    """Return document/chunk counts for the current user."""
    doc_counts = (await db.execute(
        select(Document.status, func.count(Document.id))
        .where(Document.user_id == current_user.id)
        .group_by(Document.status)
    )).all()

    chunk_count = (await db.execute(
        select(func.count(DocumentChunk.id))
        .where(DocumentChunk.user_id == current_user.id)
    )).scalar_one()

    status_map = {str(s): c for s, c in doc_counts}
    total_docs = sum(status_map.values())

    return {
        "user_id": current_user.id,
        "documents": {
            "total": total_docs,
            "completed": status_map.get("completed", 0),
            "processing": status_map.get("processing", 0),
            "pending": status_map.get("pending", 0),
            "failed": status_map.get("failed", 0),
        },
        "chunks_indexed": chunk_count,
    }
