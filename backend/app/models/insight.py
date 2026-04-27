from sqlalchemy import Column, Integer, String, Boolean, DateTime, JSON, Enum, Text
from sqlalchemy.sql import func
from .base import Base
import enum


class InsightType(str, enum.Enum):
    FREQUENT_ISSUE = "frequent_issue"
    CONFLICT = "conflict"
    GAP = "gap"
    DECISION = "decision"


class Insight(Base):
    __tablename__ = "insights"

    id = Column(Integer, primary_key=True, index=True)
    type = Column(Enum(InsightType), nullable=False, index=True)
    summary = Column(Text, nullable=False)
    evidence = Column(JSON, nullable=True)
    severity = Column(String, nullable=False, default="medium")
    is_dismissed = Column(Boolean, nullable=False, default=False)
    generated_at = Column(DateTime(timezone=True), server_default=func.now())
