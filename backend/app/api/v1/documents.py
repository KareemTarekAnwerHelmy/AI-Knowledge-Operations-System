import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.core.database import get_db
from app.core.dependencies import get_logger
from app.models.document import Document
from app.models.chunk import Chunk
from app.schemas.document import DocumentResponse, DocumentListResponse

router = APIRouter()


@router.get(
    "",
    response_model=DocumentListResponse,
    summary="List all documents",
)
async def list_documents(
    page: int = Query(default=1, ge=1, description="Page number"),
    page_size: int = Query(default=20, ge=1, le=100, description="Items per page"),
    status_filter: Optional[str] = Query(default=None, alias="status", description="Filter by status"),
    db: Session = Depends(get_db),
    logger: logging.LoggerAdapter = Depends(get_logger),
):
    """List all documents with pagination and optional status filtering."""
    query = db.query(Document)

    if status_filter:
        query = query.filter(Document.status == status_filter)

    total = query.count()
    documents = (
        query.order_by(Document.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    # Attach chunk counts
    doc_ids = [d.id for d in documents]
    chunk_counts = {}
    if doc_ids:
        counts = (
            db.query(Chunk.doc_id, func.count(Chunk.id))
            .filter(Chunk.doc_id.in_(doc_ids))
            .group_by(Chunk.doc_id)
            .all()
        )
        chunk_counts = {doc_id: count for doc_id, count in counts}

    response_docs = []
    for doc in documents:
        doc_resp = DocumentResponse(
            id=doc.id,
            title=doc.title,
            source_type=doc.source_type.value if hasattr(doc.source_type, 'value') else doc.source_type,
            file_path=doc.file_path,
            status=doc.status.value if hasattr(doc.status, 'value') else doc.status,
            checksum=doc.checksum,
            metadata=doc.extra_metadata,
            created_at=doc.created_at,
            updated_at=doc.updated_at,
            chunk_count=chunk_counts.get(doc.id, 0),
        )
        response_docs.append(doc_resp)

    logger.info(f"Listed {len(response_docs)} documents (page {page})")
    return DocumentListResponse(
        documents=response_docs,
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/{doc_id}",
    response_model=DocumentResponse,
    summary="Get document details",
)
async def get_document(
    doc_id: int,
    db: Session = Depends(get_db),
    logger: logging.LoggerAdapter = Depends(get_logger),
):
    """Retrieve a single document by ID with its chunk count."""
    document = db.query(Document).filter(Document.id == doc_id).first()
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document {doc_id} not found",
        )

    chunk_count = db.query(func.count(Chunk.id)).filter(Chunk.doc_id == doc_id).scalar()

    logger.info(f"Retrieved document {doc_id}")
    return DocumentResponse(
        id=document.id,
        title=document.title,
        source_type=document.source_type.value if hasattr(document.source_type, 'value') else document.source_type,
        file_path=document.file_path,
        status=document.status.value if hasattr(document.status, 'value') else document.status,
        checksum=document.checksum,
        metadata=document.extra_metadata,
        created_at=document.created_at,
        updated_at=document.updated_at,
        chunk_count=chunk_count or 0,
    )
