from sqlalchemy import Column, Integer, String, DateTime, JSON, Enum, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from .base import Base
import enum


class SourceType(str, enum.Enum):
    pdf = "pdf"
    txt = "txt"
    other = "other"


class DocStatus(str, enum.Enum):
    pending = "pending"
    processing = "processing"
    done = "done"
    failed = "failed"
    archived = "archived"


class Document(Base):
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False)
    source_type = Column(Enum(SourceType), nullable=False)
    file_path = Column(String, nullable=False)
    status = Column(Enum(DocStatus), nullable=False, default=DocStatus.pending)
    checksum = Column(String, unique=True, nullable=False)
    extra_metadata = Column("metadata", JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    chunks = relationship("Chunk", back_populates="document", cascade="all, delete-orphan")
