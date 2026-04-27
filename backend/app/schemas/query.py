from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime
from enum import Enum


class InsightType(str, Enum):
    FREQUENT_ISSUE = "frequent_issue"
    CONFLICT = "conflict"
    GAP = "gap"
    DECISION = "decision"


class InsightResponse(BaseModel):
    id: int
    type: InsightType
    summary: str
    evidence: Optional[dict] = None
    severity: str
    is_dismissed: bool
    generated_at: datetime

    model_config = {"from_attributes": True}


class InsightListResponse(BaseModel):
    insights: list[InsightResponse]
    total: int


class QueryRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=20)
    score_threshold: float = Field(default=0.7, ge=0.0, le=1.0)


class SourceReference(BaseModel):
    chunk_id: int
    document_id: int
    document_title: str
    content_preview: str
    relevance_score: float
    chunk_index: int


class QueryResponse(BaseModel):
    answer: str
    sources: list[SourceReference]
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: str
    rewritten_query: Optional[str] = None
