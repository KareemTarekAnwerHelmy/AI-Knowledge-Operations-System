from pydantic import BaseModel
from typing import Optional


class ChunkResponse(BaseModel):
    id: int
    doc_id: int
    content: str
    chunk_index: int
    chroma_id: str
    token_count: int
    metadata: Optional[dict] = None

    model_config = {"from_attributes": True}


class ChunkWithScore(BaseModel):
    chunk: ChunkResponse
    score: float
    source: str = "vector"
