import json
import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_logger, rate_limit
from app.models.insight import Insight
from app.schemas.query import QueryRequest, QueryResponse, InsightListResponse, InsightResponse
from app.services.ai.service import AIQueryService
from app.core.redis import CacheService

router = APIRouter()


@router.post(
    "/query",
    response_model=QueryResponse,
    summary="Ask a question against the knowledge base",
)
async def ai_query(
    request: QueryRequest,
    db: Session = Depends(get_db),
    logger: logging.LoggerAdapter = Depends(get_logger),
    _: None = Depends(rate_limit),
):
    """Execute the full RAG pipeline: rewrite → retrieve → generate cited answer.

    Returns an answer with source citations, confidence score, and reasoning.
    """
    logger.info(f"AI query received: {request.question[:100]}...")

    try:
        service = AIQueryService(db=db)
        response = service.query(
            question=request.question,
            top_k=request.top_k,
            score_threshold=request.score_threshold,
        )
        return response
    except Exception as exc:
        logger.error(f"AI query failed: {exc}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Query processing failed: {str(exc)}",
        )


@router.post(
    "/query/stream",
    summary="Ask a question with streaming response",
)
async def ai_query_stream(
    request: QueryRequest,
    db: Session = Depends(get_db),
    logger: logging.LoggerAdapter = Depends(get_logger),
    _: None = Depends(rate_limit),
):
    """Execute the RAG pipeline with Server-Sent Events (SSE) streaming.

    Returns a streaming response where each chunk is a piece of the answer.
    """
    logger.info(f"AI streaming query received: {request.question[:100]}...")

    try:
        service = AIQueryService(db=db)

        def event_stream():
            try:
                for chunk in service.query_stream(
                    question=request.question,
                    top_k=request.top_k,
                    score_threshold=request.score_threshold,
                ):
                    yield f"data: {json.dumps({'content': chunk})}\n\n"
                yield f"data: {json.dumps({'done': True})}\n\n"
            except Exception as exc:
                yield f"data: {json.dumps({'error': str(exc)})}\n\n"

        return StreamingResponse(
            event_stream(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )
    except Exception as exc:
        logger.error(f"AI streaming query failed: {exc}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Streaming query failed: {str(exc)}",
        )


@router.get(
    "/insights",
    response_model=InsightListResponse,
    summary="Get AI-generated insights",
)
async def get_insights(
    type_filter: Optional[str] = Query(default=None, alias="type", description="Filter by insight type"),
    include_dismissed: bool = Query(default=False, description="Include dismissed insights"),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    logger: logging.LoggerAdapter = Depends(get_logger),
):
    """Retrieve AI-generated insights with optional filtering."""
    # Check cache first
    cache_key = f"insights:{type_filter}:{include_dismissed}:{limit}"
    cached_data = CacheService.get(cache_key)
    if cached_data:
        logger.info("Serving insights from cache")
        return InsightListResponse(**cached_data)

    query = db.query(Insight)

    if type_filter:
        from app.models.insight import InsightType
        try:
            # Validate that it's a known type, then use the lowercase value directly
            target_type = InsightType(type_filter.lower())
            query = query.filter(Insight.type == target_type.value)
        except ValueError:
            return InsightListResponse(insights=[], total=0)

    if not include_dismissed:
        query = query.filter(Insight.is_dismissed == False)

    total = query.count()
    insights = query.order_by(Insight.generated_at.desc()).limit(limit).all()

    response_insights = [
        InsightResponse(
            id=i.id,
            type=i.type.value if hasattr(i.type, 'value') else i.type,
            summary=i.summary,
            evidence=i.evidence,
            severity=i.severity,
            is_dismissed=i.is_dismissed,
            generated_at=i.generated_at,
        )
        for i in insights
    ]

    logger.info(f"Returned {len(response_insights)} insights")
    
    response = InsightListResponse(insights=response_insights, total=total)
    # Cache for 5 minutes
    CacheService.set(cache_key, response.model_dump(mode="json"), ttl=300)
    
    return response


@router.post(
    "/insights/{insight_id}/dismiss",
    summary="Dismiss an insight",
    status_code=status.HTTP_200_OK,
)
async def dismiss_insight(
    insight_id: int,
    db: Session = Depends(get_db),
    logger: logging.LoggerAdapter = Depends(get_logger),
):
    """Mark an insight as dismissed."""
    insight = db.query(Insight).filter(Insight.id == insight_id).first()
    if not insight:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Insight {insight_id} not found",
        )

    insight.is_dismissed = True
    db.commit()
    
    # Invalidate cache loosely by letting TTL expire, or we could delete keys. 
    # For simplicity, we just rely on TTL for the insights list.
    
    logger.info(f"Dismissed insight {insight_id}")
    return {"message": f"Insight {insight_id} dismissed"}
