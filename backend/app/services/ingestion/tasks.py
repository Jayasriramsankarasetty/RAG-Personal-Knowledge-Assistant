import asyncio, logging
from celery import Celery
from app.core.config import settings

logger = logging.getLogger(__name__)

celery_app = Celery("rag_worker", broker=settings.celery_broker_url, backend=settings.celery_result_backend)
celery_app.conf.update(
    task_serializer="json", result_serializer="json", accept_content=["json"],
    timezone="UTC", enable_utc=True, task_track_started=True, task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_routes={"app.services.ingestion.tasks.ingest_document": {"queue": "ingestion"}},
)


@celery_app.task(bind=True, name="app.services.ingestion.tasks.ingest_document",
                 max_retries=3, default_retry_delay=30)
def ingest_document(self, document_id: int, file_path: str, user_id: int):
    async def _run():
        from app.db.session import AsyncSessionLocal
        from app.models.document import Document
        from app.services.ingestion.pipeline import IngestionPipeline
        from sqlalchemy import select

        pipeline = IngestionPipeline()
        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(Document).where(Document.id == document_id, Document.user_id == user_id)
            )
            doc = result.scalar_one_or_none()
            if not doc:
                logger.error(f"Document {document_id} not found")
                return
            await pipeline.process_document(doc, file_path, db)

    try:
        loop = asyncio.new_event_loop()
        loop.run_until_complete(_run())
        loop.close()
    except Exception as exc:
        raise self.retry(exc=exc, countdown=30 * (self.request.retries + 1))
