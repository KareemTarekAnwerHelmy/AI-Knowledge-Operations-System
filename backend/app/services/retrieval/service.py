import logging
from typing import Optional

from sqlalchemy.orm import Session

from app.services.retrieval.vector_search import VectorSearchService
from app.services.retrieval.keyword_search import KeywordSearchService
from app.services.retrieval.fusion import ReciprocalRankFusion

logger = logging.getLogger("aiops")


class RetrievalService:
    """Orchestrates hybrid retrieval: vector search + keyword search + RRF fusion."""

    def __init__(self, db: Session, api_key: Optional[str] = None):
        self.db = db
        self.vector_search = VectorSearchService(api_key=api_key)
        self.keyword_search = KeywordSearchService(db=db)
        self.fusion = ReciprocalRankFusion(k=60)

    def retrieve(
        self,
        query: str,
        top_k: int = 5,
        score_threshold: float = 0.7,
    ) -> list[dict]:
        """Run hybrid retrieval pipeline.

        Steps:
        1. Vector search ChromaDB (top 10)
        2. Keyword search PostgreSQL FTS (top 10)
        3. Merge via Reciprocal Rank Fusion
        4. Filter by score threshold
        5. Return top_k results

        Args:
            query: The search query string.
            top_k: Number of final results to return.
            score_threshold: Minimum RRF score to include.

        Returns:
            List of merged, scored result dicts.
        """
        logger.info(f"Running hybrid retrieval for query: {query[:100]}...")

        # Step 1: Vector search
        vector_results = self.vector_search.search(query, top_k=10)

        # Step 2: Keyword search
        keyword_results = self.keyword_search.search(query, top_k=10)

        # Step 3-5: Fuse, filter, and rank
        fused_results = self.fusion.fuse(
            vector_results=vector_results,
            keyword_results=keyword_results,
            score_threshold=score_threshold,
            top_k=top_k,
        )

        # Enrich and VERIFY results (filter out orphaned vectors from ChromaDB)
        verified_results = []
        for result in fused_results:
            chroma_id = result.get("chroma_id")
            if not chroma_id:
                continue

            from app.models.chunk import Chunk
            from app.models.document import Document
            
            # Fetch the actual chunk record from DB to verify it hasn't been deleted
            chunk = (
                self.db.query(Chunk)
                .filter(Chunk.chroma_id == chroma_id)
                .first()
            )
            
            if chunk:
                # Enrich with fresh metadata from DB
                result["chunk_id"] = chunk.id
                result["doc_id"] = chunk.doc_id
                result["chunk_index"] = chunk.chunk_index
                result["token_count"] = chunk.token_count
                
                # Get the most accurate title
                if chunk.extra_metadata and "document_title" in chunk.extra_metadata:
                    result["document_title"] = chunk.extra_metadata["document_title"]
                elif chunk.document:
                    result["document_title"] = chunk.document.title
                else:
                    result["document_title"] = "Untitled Document"
                
                verified_results.append(result)
            else:
                logger.warning(f"Skipping orphaned vector in ChromaDB: {chroma_id}")

        logger.info(f"Hybrid retrieval returned {len(verified_results)} verified results")
        return verified_results
