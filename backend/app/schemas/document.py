from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime
from enum import Enum


class SourceType(str, Enum):
    pdf = "pdf"
    txt = "txt"
    other = "other"


class DocStatus(str, Enum):
    pending = "pending"
    processing = "processing"
    done = "done"
    failed = "failed"
    archived = "archived"


class DocumentBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=500)
    source_type: SourceType
    metadata: Optional[dict] = None


class DocumentCreate(DocumentBase):
    file_path: str
    checksum: str


class DocumentResponse(BaseModel):
    id: int
    title: str
    source_type: SourceType
    file_path: str
    status: DocStatus
    checksum: str
    metadata: Optional[dict] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    chunk_count: int = 0

    model_config = {"from_attributes": True}


class DocumentListResponse(BaseModel):
    documents: list[DocumentResponse]
    total: int
    page: int
    page_size: int


class IngestResponse(BaseModel):
    message: str
    document_ids: list[int]
    task_ids: list[str]


class IngestSourceRequest(BaseModel):
    url: str = Field(..., description="URL of the source to ingest")
    title: Optional[str] = Field(None, description="Optional title override")
    metadata: Optional[dict] = None


class DeleteResponse(BaseModel):
    message: str
    document_id: int


class BulkDeleteResponse(BaseModel):
    message: str
    deleted_count: int


class ArchiveResponse(BaseModel):
    message: str
    document_id: int
    status: str
