import hashlib
import logging
import os
import shutil
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_logger, rate_limit
from app.models.document import Document, DocStatus, SourceType
from app.schemas.document import IngestResponse, IngestSourceRequest
from app.workers.ingestion_tasks import process_document

router = APIRouter()

UPLOAD_DIR = os.environ.get("UPLOAD_DIR", "./uploads")


@router.post(
    "/files",
    response_model=IngestResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Upload files for ingestion",
)
async def ingest_files(
    files: list[UploadFile] = File(..., description="PDF, TXT, MD, or JSON files to ingest"),
    db: Session = Depends(get_db),
    logger: logging.LoggerAdapter = Depends(get_logger),
    _: None = Depends(rate_limit),
):
    """Accept one or more file uploads, create document records, and queue ingestion tasks.

    Returns 202 Accepted with document IDs and Celery task IDs for tracking.
    """
    os.makedirs(UPLOAD_DIR, exist_ok=True)

    document_ids: list[int] = []
    task_ids: list[str] = []
    errors: list[str] = []

    for file in files:
        # Validate file type
        filename = file.filename or "unnamed"
        suffix = Path(filename).suffix.lower()

        if suffix not in (".pdf", ".txt", ".md", ".json", ".docx"):
            errors.append(f"Unsupported file type: {filename}")
            continue

        if suffix == ".pdf":
            source_type = SourceType.pdf
        elif suffix == ".json":
            source_type = SourceType.other
        else:
            source_type = SourceType.txt

        # Save file to disk
        file_path = os.path.join(UPLOAD_DIR, filename)
        try:
            with open(file_path, "wb") as f:
                content = await file.read()
                f.write(content)
        except Exception as exc:
            errors.append(f"Failed to save {filename}: {str(exc)}")
            continue

        # Compute checksum for deduplication
        checksum = hashlib.sha256(content).hexdigest()

        # Check for duplicate
        existing = db.query(Document).filter(Document.checksum == checksum).first()
        if existing:
            logger.info(f"Duplicate detected for {filename} (doc_id={existing.id})")
            errors.append(f"Duplicate file: {filename} (matches document #{existing.id})")
            os.remove(file_path)
            continue

        # Create document record
        document = Document(
            title=Path(filename).stem,
            source_type=source_type,
            file_path=file_path,
            status=DocStatus.pending,
            checksum=checksum,
            extra_metadata={"original_filename": filename, "file_size": len(content)},
        )
        db.add(document)
        db.flush()

        document_ids.append(document.id)
        logger.info(f"Created document {document.id}: {filename}")

    db.commit()

    # Queue Celery tasks for each document
    for doc_id in document_ids:
        task = process_document.delay(doc_id)
        task_ids.append(task.id)
        logger.info(f"Queued ingestion task {task.id} for document {doc_id}")

    if errors and not document_ids:
        # Check if it's primarily a duplicate issue
        is_duplicate = all("Duplicate file" in e for e in errors)
        error_msg = "This file is already in your library" if is_duplicate else "All files failed validation"
        
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"message": error_msg, "errors": errors},
        )

    message = f"Queued {len(document_ids)} document(s) for ingestion"
    if errors:
        message += f" ({len(errors)} skipped)"

    return IngestResponse(
        message=message,
        document_ids=document_ids,
        task_ids=task_ids,
    )


@router.post(
    "/source",
    response_model=IngestResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Ingest from a URL source",
)
async def ingest_source(
    request: IngestSourceRequest,
    db: Session = Depends(get_db),
    logger: logging.LoggerAdapter = Depends(get_logger),
    _: None = Depends(rate_limit),
):
    """Accept a URL source, download content, and queue for ingestion."""
    import httpx

    os.makedirs(UPLOAD_DIR, exist_ok=True)

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(request.url)
            response.raise_for_status()
            content = response.content
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to fetch URL: {str(exc)}",
        )

    checksum = hashlib.sha256(content).hexdigest()

    # Check duplicate
    existing = db.query(Document).filter(Document.checksum == checksum).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Duplicate content (matches document #{existing.id})",
        )

    # Determine file type from URL or content-type
    url_path = Path(request.url.split("?")[0])
    suffix = url_path.suffix.lower() if url_path.suffix else ".txt"
    if suffix not in (".pdf", ".txt", ".md", ".json", ".docx"):
        suffix = ".txt"

    if suffix == ".pdf":
        source_type = SourceType.pdf
    elif suffix == ".json":
        source_type = SourceType.other
    else:
        source_type = SourceType.txt
    title = request.title or url_path.stem or "url-document"
    filename = f"{title}{suffix}"
    file_path = os.path.join(UPLOAD_DIR, filename)

    with open(file_path, "wb") as f:
        f.write(content)

    document = Document(
        title=title,
        source_type=source_type,
        file_path=file_path,
        status=DocStatus.pending,
        checksum=checksum,
        extra_metadata={"source_url": request.url, "file_size": len(content), **(request.metadata or {})},
    )
    db.add(document)
    db.commit()
    db.refresh(document)

    task = process_document.delay(document.id)
    logger.info(f"Queued ingestion task {task.id} for URL source document {document.id}")

    return IngestResponse(
        message="Queued 1 document for ingestion from URL",
        document_ids=[document.id],
        task_ids=[task.id],
    )
