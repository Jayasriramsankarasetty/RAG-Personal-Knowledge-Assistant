import logging
from datetime import datetime, timezone
from pathlib import Path
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import settings
from app.models.document import Document, DocumentChunk, DocumentStatus, DocumentType
from app.services.ingestion.chunker import TextChunker
from app.services.ingestion.extractor import TextExtractor
from app.services.retrieval.embedder import EmbeddingService
from app.services.retrieval.vector_store import VectorStoreService

logger = logging.getLogger(__name__)


class IngestionPipeline:
    def __init__(self):
        self.extractor = TextExtractor()
        self.chunker = TextChunker(settings.chunk_size, settings.chunk_overlap)
        self.embedder = EmbeddingService()
        self.vector_store = VectorStoreService()

    async def process_document(self, document: Document, file_path: str, db: AsyncSession):
        logger.info(f"[Doc {document.id}] Starting ingestion")
        try:
            document.status = DocumentStatus.PROCESSING
            await db.commit()

            raw_text = await self.extractor.extract(file_path, document.doc_type)
            if not raw_text.strip():
                raise ValueError("Extracted text is empty")

            chunks = self.chunker.chunk(raw_text)
            if len(chunks) > settings.max_chunks_per_doc:
                chunks = chunks[:settings.max_chunks_per_doc]

            embeddings = await self.embedder.embed_batch(chunks)

            db_chunks = []
            for idx, (text, emb) in enumerate(zip(chunks, embeddings)):
                vid = await self.vector_store.add_vector(emb, {
                    "document_id": document.id, "user_id": document.user_id,
                    "chunk_index": idx, "document_title": document.title,
                })
                db_chunks.append(DocumentChunk(
                    document_id=document.id, user_id=document.user_id,
                    chunk_index=idx, content=text, vector_id=vid,
                    token_count=len(text.split()),
                    chunk_metadata={"char_count": len(text), "doc_title": document.title},
                ))

            db.add_all(db_chunks)
            document.status = DocumentStatus.COMPLETED
            document.chunk_count = len(chunks)
            document.processed_at = datetime.now(timezone.utc)
            document.error_message = None
            await db.commit()
            logger.info(f"[Doc {document.id}] ✅ Done — {len(chunks)} chunks")

        except Exception as exc:
            logger.error(f"[Doc {document.id}] ❌ Failed: {exc}", exc_info=True)
            document.status = DocumentStatus.FAILED
            document.error_message = str(exc)
            await db.commit()
            raise

    @staticmethod
    def detect_document_type(filename: str) -> DocumentType:
        return {".pdf": DocumentType.PDF, ".txt": DocumentType.TXT,
                ".docx": DocumentType.DOCX, ".md": DocumentType.MD
                }.get(Path(filename).suffix.lower(), DocumentType.UNKNOWN)
