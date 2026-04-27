import hashlib
import logging
import uuid
from typing import Optional

import chromadb
from sqlalchemy.orm import Session

from app.core.settings import settings
from app.models.document import Document, DocStatus
from app.models.chunk import Chunk
from app.services.ingestion.extractor import TextExtractor
from app.services.ingestion.chunker import SentenceAwareChunker, TextChunk
from app.services.ingestion.embedder import EmbeddingService

logger = logging.getLogger("aiops")


class IngestionService:
    """Orchestrates the full ingestion pipeline: extract → chunk → embed → store."""

    def __init__(self, db: Session, api_key: Optional[str] = None):
        self.db = db
        self.extractor = TextExtractor()
        self.chunker = SentenceAwareChunker(chunk_size=512, overlap=50)
        self.embedder = EmbeddingService(api_key=api_key)
        self.chroma_client = chromadb.HttpClient(host=self._parse_chroma_host(), port=self._parse_chroma_port())
        self.collection_name = "knowledge_chunks_hf" if settings.HF_TOKEN else "knowledge_chunks"
        self.collection = self.chroma_client.get_or_create_collection(
            name=self.collection_name,
            metadata={"hnsw:space": "cosine"},
        )

    def _parse_chroma_host(self) -> str:
        url = settings.CHROMA_URL.rstrip("/")
        return url.replace("http://", "").replace("https://", "").split(":")[0]

    def _parse_chroma_port(self) -> int:
        url = settings.CHROMA_URL.rstrip("/")
        parts = url.replace("http://", "").replace("https://", "").split(":")
        return int(parts[1]) if len(parts) > 1 else 8000

    def compute_checksum(self, file_path: str) -> str:
        """Compute SHA-256 checksum of a file for deduplication."""
        sha256 = hashlib.sha256()
        with open(file_path, "rb") as f:
            for block in iter(lambda: f.read(8192), b""):
                sha256.update(block)
        return sha256.hexdigest()

    def is_duplicate(self, checksum: str) -> bool:
        """Check if a document with the same checksum already exists."""
        existing = self.db.query(Document).filter(Document.checksum == checksum).first()
        return existing is not None

    def ingest_document(self, doc_id: int) -> None:
        """Run the full ingestion pipeline for a single document.

        Steps:
        1. Load document record from DB
        2. Update status to PROCESSING
        3. Extract text from file
        4. Chunk text into sentence-aware segments
        5. Generate embeddings in batches
        6. Store chunks in PostgreSQL and ChromaDB
        7. Update status to DONE (or FAILED on error)
        """
        document = self.db.query(Document).filter(Document.id == doc_id).first()
        if not document:
            logger.error(f"Document {doc_id} not found")
            return

        try:
            # Mark as processing
            document.status = DocStatus.processing
            self.db.commit()
            logger.info(f"Processing document {doc_id}: {document.title}")

            # Step 1: Extract text
            raw_text = self.extractor.extract(document.file_path)
            if not raw_text.strip():
                raise ValueError(f"No text extracted from {document.file_path}")

            # Step 2: Chunk text
            text_chunks: list[TextChunk] = self.chunker.chunk(raw_text)
            if not text_chunks:
                raise ValueError("Chunking produced zero chunks")

            logger.info(f"Document {doc_id}: {len(text_chunks)} chunks created")

            # Step 3: Generate embeddings
            chunk_texts = [c.content for c in text_chunks]
            embeddings = self.embedder.embed(chunk_texts)

            # Step 4: Store in PostgreSQL + ChromaDB
            self._store_chunks(document, text_chunks, embeddings)

            # Step 5: Mark as done
            document.status = DocStatus.done
            self.db.commit()
            logger.info(f"Document {doc_id} ingestion complete: {len(text_chunks)} chunks stored")

        except Exception as exc:
            logger.error(f"Ingestion failed for document {doc_id}: {exc}")
            self.db.rollback()
            document = self.db.query(Document).filter(Document.id == doc_id).first()
            if document:
                document.status = DocStatus.failed
                self.db.commit()
            raise

    def _store_chunks(
        self,
        document: Document,
        text_chunks: list[TextChunk],
        embeddings: list[list[float]],
    ) -> None:
        """Store chunks in both PostgreSQL and ChromaDB atomically."""
        chroma_ids: list[str] = []
        chroma_documents: list[str] = []
        chroma_embeddings: list[list[float]] = []
        chroma_metadatas: list[dict] = []

        for chunk, embedding in zip(text_chunks, embeddings):
            chroma_id = f"doc_{document.id}_chunk_{chunk.chunk_index}_{uuid.uuid4().hex[:8]}"

            # Save to PostgreSQL
            db_chunk = Chunk(
                doc_id=document.id,
                content=chunk.content,
                chunk_index=chunk.chunk_index,
                chroma_id=chroma_id,
                token_count=chunk.token_count,
                extra_metadata={
                    "document_title": document.title,
                    "source_type": document.source_type.value if hasattr(document.source_type, 'value') else document.source_type,
                },
            )
            self.db.add(db_chunk)

            # Prepare ChromaDB batch
            chroma_ids.append(chroma_id)
            chroma_documents.append(chunk.content)
            chroma_embeddings.append(embedding)
            chroma_metadatas.append({
                "doc_id": document.id,
                "document_title": document.title,
                "chunk_index": chunk.chunk_index,
                "token_count": chunk.token_count,
            })

        # Flush PostgreSQL
        self.db.flush()

        # Batch upsert to ChromaDB
        batch_size = 100
        for i in range(0, len(chroma_ids), batch_size):
            self.collection.upsert(
                ids=chroma_ids[i : i + batch_size],
                documents=chroma_documents[i : i + batch_size],
                embeddings=chroma_embeddings[i : i + batch_size],
                metadatas=chroma_metadatas[i : i + batch_size],
            )

        logger.info(f"Stored {len(chroma_ids)} chunks in PostgreSQL + ChromaDB")
