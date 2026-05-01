import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.core.database import get_db
from app.core.dependencies import get_logger
from app.models.document import Document, DocStatus
from app.models.chunk import Chunk
from app.schemas.document import (
    DocumentResponse,
    DocumentListResponse,
    DeleteResponse,
    BulkDeleteResponse,
    ArchiveResponse,
)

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


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _delete_chroma_vectors(chroma_ids: list[str], logger: logging.LoggerAdapter) -> None:
    """Best-effort removal of vectors from ChromaDB (non-fatal on failure)."""
    if not chroma_ids:
        return
    try:
        from app.core.chroma import get_chroma_collection
        collection = get_chroma_collection()
        collection.delete(ids=chroma_ids)
        logger.info(f"Deleted {len(chroma_ids)} vectors from ChromaDB")
    except Exception as exc:
        logger.warning(f"ChromaDB vector cleanup failed (non-fatal): {exc}")


def _delete_related_insights(chunk_ids: list[int], db: Session, logger: logging.LoggerAdapter) -> None:
    """Delete insights that reference any of the given chunk IDs."""
    if not chunk_ids:
        return
    
    from app.models.insight import Insight
    
    chunk_id_set = set(chunk_ids)
    insights = db.query(Insight).all()
    deleted_count = 0
    
    for insight in insights:
        if insight.evidence and isinstance(insight.evidence, dict):
            ev_chunks = insight.evidence.get("chunk_ids", [])
            if isinstance(ev_chunks, list):
                if any(c_id in chunk_id_set for c_id in ev_chunks):
                    db.delete(insight)
                    deleted_count += 1
    
    if deleted_count > 0:
        logger.info(f"Deleted {deleted_count} insights related to deleted documents")

    # Invalidate insights cache
    try:
        from app.core.redis import redis_client
        keys = redis_client.keys("insights:*")
        if keys:
            redis_client.delete(*keys)
    except Exception as exc:
        logger.warning(f"Failed to clear insights cache: {exc}")


# ─── Delete single ─────────────────────────────────────────────────────────────

@router.delete(
    "/all",
    response_model=BulkDeleteResponse,
    summary="Delete all documents",
)
async def delete_all_documents(
    status_filter: Optional[str] = Query(
        default=None,
        alias="status",
        description="Only delete documents with this status (omit to delete all)",
    ),
    db: Session = Depends(get_db),
    logger: logging.LoggerAdapter = Depends(get_logger),
):
    """
    Permanently delete all documents (and their chunks) from the database and
    remove their vectors from ChromaDB.  Pass `?status=failed` to delete only
    documents with a specific status.
    """
    query = db.query(Document)
    if status_filter:
        query = query.filter(Document.status == status_filter)

    documents = query.all()
    if not documents:
        return BulkDeleteResponse(message="No documents matched the filter.", deleted_count=0)

    doc_ids = [d.id for d in documents]

    # Collect chroma_ids and chunk_ids before the cascade delete wipes the chunks table
    chunk_rows = (
        db.query(Chunk.id, Chunk.chroma_id)
        .filter(Chunk.doc_id.in_(doc_ids))
        .all()
    )
    chunk_ids_list = [row[0] for row in chunk_rows if row[0] is not None]
    chroma_ids_list = [row[1] for row in chunk_rows if row[1]]

    # Delete related insights (if deleting everything, wipe all insights)
    if not status_filter:
        from app.models.insight import Insight
        deleted = db.query(Insight).delete()
        logger.info(f"Wiped {deleted} insights during full Delete All")
        try:
            from app.core.redis import redis_client
            keys = redis_client.keys("insights:*")
            if keys:
                redis_client.delete(*keys)
        except Exception as exc:
            pass
    else:
        _delete_related_insights(chunk_ids_list, db, logger)

    for doc in documents:
        db.delete(doc)
    db.commit()

    _delete_chroma_vectors(chroma_ids_list, logger)

    logger.info(f"Bulk deleted {len(doc_ids)} documents")
    return BulkDeleteResponse(
        message=f"Successfully deleted {len(doc_ids)} document(s).",
        deleted_count=len(doc_ids),
    )


@router.delete(
    "/{doc_id}",
    response_model=DeleteResponse,
    summary="Delete a single document",
)
async def delete_document(
    doc_id: int,
    db: Session = Depends(get_db),
    logger: logging.LoggerAdapter = Depends(get_logger),
):
    """
    Permanently delete a document and all its associated chunks from the
    database and remove its vectors from ChromaDB.
    """
    document = db.query(Document).filter(Document.id == doc_id).first()
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document {doc_id} not found",
        )

    chunk_rows = (
        db.query(Chunk.id, Chunk.chroma_id)
        .filter(Chunk.doc_id == doc_id)
        .all()
    )
    chunk_ids_list = [row[0] for row in chunk_rows if row[0] is not None]
    chroma_ids_list = [row[1] for row in chunk_rows if row[1]]

    # Delete related insights
    _delete_related_insights(chunk_ids_list, db, logger)

    title = document.title
    db.delete(document)
    db.commit()

    _delete_chroma_vectors(chroma_ids_list, logger)

    logger.info(f"Deleted document {doc_id}")
    return DeleteResponse(
        message=f"Document '{title}' deleted successfully.",
        document_id=doc_id,
    )


# ─── Archive ───────────────────────────────────────────────────────────────────

@router.patch(
    "/{doc_id}/archive",
    response_model=ArchiveResponse,
    summary="Archive a document",
)
async def archive_document(
    doc_id: int,
    db: Session = Depends(get_db),
    logger: logging.LoggerAdapter = Depends(get_logger),
):
    """
    Set a document's status to 'archived'.  Archived documents remain in the
    database and vector store but are excluded from the default listing.
    """
    document = db.query(Document).filter(Document.id == doc_id).first()
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document {doc_id} not found",
        )

    if document.status == DocStatus.archived:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Document {doc_id} is already archived",
        )

    document.status = DocStatus.archived
    db.commit()
    db.refresh(document)

    logger.info(f"Archived document {doc_id}")
    return ArchiveResponse(
        message=f"Document '{document.title}' archived successfully.",
        document_id=doc_id,
        status="archived",
    )
