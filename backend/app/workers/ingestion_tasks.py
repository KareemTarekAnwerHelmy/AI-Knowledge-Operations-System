import logging

from app.workers.celery_app import celery_app
from app.core.database import SessionLocal
from app.services.ingestion.service import IngestionService

logger = logging.getLogger("aiops")


@celery_app.task(
    bind=True,
    name="app.workers.ingestion_tasks.process_document",
    max_retries=3,
    default_retry_delay=30,
    acks_late=True,
)
def process_document(self, doc_id: int) -> dict:
    """Celery task that runs the full ingestion pipeline for a document.

    Retries up to 3 times with 30-second delays on transient failures.
    """
    logger.info(f"[Task {self.request.id}] Starting ingestion for document {doc_id}")
    db = SessionLocal()
    try:
        service = IngestionService(db=db)
        service.ingest_document(doc_id)
        logger.info(f"[Task {self.request.id}] Ingestion complete for document {doc_id}")
        return {"status": "success", "doc_id": doc_id}
    except Exception as exc:
        logger.error(f"[Task {self.request.id}] Ingestion failed for document {doc_id}: {exc}")
        try:
            self.retry(exc=exc)
        except self.MaxRetriesExceededError:
            logger.error(f"[Task {self.request.id}] Max retries exceeded for document {doc_id}")
            return {"status": "failed", "doc_id": doc_id, "error": str(exc)}
    finally:
        db.close()
