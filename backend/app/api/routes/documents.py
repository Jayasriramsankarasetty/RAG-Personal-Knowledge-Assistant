import os
from pathlib import Path
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import settings
from app.core.dependencies import get_current_active_user, get_db
from app.models.document import Document, DocumentStatus
from app.schemas.document import DocumentListResponse, DocumentResponse, DocumentUploadResponse
from app.services.ingestion.pipeline import IngestionPipeline
from app.services.ingestion.tasks import ingest_document

router = APIRouter(prefix="/documents", tags=["Documents"])
ALLOWED = {".pdf", ".txt", ".docx", ".md"}
MAX_BYTES = settings.max_file_size_mb * 1024 * 1024

# Use shared uploads directory instead of /tmp to ensure worker can access files
UPLOADS_DIR = Path("./data/uploads")
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)


@router.post("/upload", response_model=DocumentUploadResponse, status_code=202)
async def upload(
    file: UploadFile = File(...),
    title: str = Form(None),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_active_user),
):
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED:
        raise HTTPException(400, f"Unsupported type '{suffix}'. Allowed: {', '.join(ALLOWED)}")

    content = await file.read(MAX_BYTES + 1)
    if len(content) > MAX_BYTES:
        raise HTTPException(413, f"File exceeds {settings.max_file_size_mb}MB limit")

    # Save file to shared uploads directory
    user_uploads_dir = UPLOADS_DIR / str(current_user.id)
    user_uploads_dir.mkdir(parents=True, exist_ok=True)
    tmp_path = user_uploads_dir / f"{Path(file.filename or 'file').stem}_{os.urandom(8).hex()}{Path(file.filename or '').suffix}"
    tmp_path.write_bytes(content)

    doc = Document(
        user_id=current_user.id,
        title=title or Path(file.filename or "upload").stem,
        original_filename=file.filename or "upload",
        doc_type=IngestionPipeline.detect_document_type(file.filename or ""),
        status=DocumentStatus.PENDING,
        file_size=len(content),
        storage_path=str(tmp_path),
    )
    db.add(doc)
    await db.commit()
    await db.refresh(doc)

    ingest_document.delay(document_id=doc.id, file_path=str(tmp_path), user_id=current_user.id)
    return DocumentUploadResponse.model_validate(doc)


@router.get("", response_model=DocumentListResponse)
async def list_docs(
    page: int = 1, page_size: int = 20,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_active_user),
):
    total = (await db.execute(
        select(func.count(Document.id)).where(Document.user_id == current_user.id)
    )).scalar_one()
    docs = (await db.execute(
        select(Document).where(Document.user_id == current_user.id)
        .order_by(Document.created_at.desc())
        .offset((page - 1) * page_size).limit(page_size)
    )).scalars().all()
    return DocumentListResponse(
        documents=[DocumentResponse.model_validate(d) for d in docs],
        total=total, page=page, page_size=page_size,
    )


@router.get("/{doc_id}", response_model=DocumentResponse)
async def get_doc(doc_id: int, db: AsyncSession = Depends(get_db),
                  current_user=Depends(get_current_active_user)):
    doc = (await db.execute(
        select(Document).where(Document.id == doc_id, Document.user_id == current_user.id)
    )).scalar_one_or_none()
    if not doc:
        raise HTTPException(404, "Document not found")
    return DocumentResponse.model_validate(doc)


@router.delete("/{doc_id}", status_code=204)
async def delete_doc(doc_id: int, db: AsyncSession = Depends(get_db),
                     current_user=Depends(get_current_active_user)):
    doc = (await db.execute(
        select(Document).where(Document.id == doc_id, Document.user_id == current_user.id)
    )).scalar_one_or_none()
    if not doc:
        raise HTTPException(404, "Document not found")
    from app.services.retrieval.vector_store import VectorStoreService
    await VectorStoreService().delete_document_vectors(current_user.id, doc_id)
    if doc.storage_path and os.path.exists(doc.storage_path):
        os.remove(doc.storage_path)
    await db.delete(doc)
    await db.commit()
