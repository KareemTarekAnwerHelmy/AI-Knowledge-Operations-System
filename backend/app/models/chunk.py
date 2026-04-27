from sqlalchemy import Column, Integer, String, ForeignKey, JSON, Text
from sqlalchemy.orm import relationship
from .base import Base


class Chunk(Base):
    __tablename__ = "chunks"

    id = Column(Integer, primary_key=True, index=True)
    doc_id = Column(Integer, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)
    content = Column(Text, nullable=False)
    chunk_index = Column(Integer, nullable=False)
    chroma_id = Column(String, unique=True, nullable=False, index=True)
    token_count = Column(Integer, nullable=False, default=0)
    extra_metadata = Column("metadata", JSON, nullable=True)

    document = relationship("Document", back_populates="chunks")
