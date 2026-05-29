from datetime import datetime
from pydantic import BaseModel, Field
from app.models.document import DocumentStatus, DocumentType


class DocumentUploadResponse(BaseModel):
    id: int
    title: str
    original_filename: str
    doc_type: DocumentType
    status: DocumentStatus
    file_size: int
    message: str = "Document uploaded. Processing started in background."
    model_config = {"from_attributes": True}


class DocumentResponse(BaseModel):
    id: int
    title: str
    original_filename: str
    doc_type: DocumentType
    status: DocumentStatus
    chunk_count: int
    file_size: int
    doc_metadata: dict | None
    error_message: str | None
    created_at: datetime
    processed_at: datetime | None
    model_config = {"from_attributes": True}


class DocumentListResponse(BaseModel):
    documents: list[DocumentResponse]
    total: int
    page: int
    page_size: int


class QueryRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    document_ids: list[int] | None = None
    top_k: int = Field(default=5, ge=1, le=20)
    stream: bool = True
    hybrid_alpha: float = Field(default=0.5, ge=0.0, le=1.0)


class SourceChunk(BaseModel):
    document_id: int
    document_title: str
    chunk_index: int
    content: str
    relevance_score: float


class QueryResponse(BaseModel):
    query: str
    answer: str
    sources: list[SourceChunk]
    model_used: str
    processing_time_ms: int
