import logging

from sqlalchemy import func, text
from sqlalchemy.orm import Session

from app.models.chunk import Chunk
from app.models.document import Document

logger = logging.getLogger("aiops")


class KeywordSearchService:
    """Performs PostgreSQL full-text search (FTS) on chunk content."""

    def __init__(self, db: Session):
        self.db = db

    def search(self, query: str, top_k: int = 10) -> list[dict]:
        """Run a PostgreSQL full-text search query against the chunks table.

        Uses ts_rank_cd for relevance scoring with the 'english' text search config.

        Args:
            query: The search query string.
            top_k: Maximum number of results to return.

        Returns:
            List of dicts with keys: chunk_id, chroma_id, content, doc_id, document_title, score, source.
        """
        # Sanitize query for tsquery: join terms with & (AND)
        terms = query.strip().split()
        if not terms:
            return []
        ts_query = " & ".join(terms)

        try:
            results = (
                self.db.query(
                    Chunk.id,
                    Chunk.chroma_id,
                    Chunk.content,
                    Chunk.doc_id,
                    Chunk.chunk_index,
                    Chunk.token_count,
                    Chunk.metadata,
                    func.ts_rank_cd(
                        func.to_tsvector("english", Chunk.content),
                        func.to_tsquery("english", ts_query),
                    ).label("rank"),
                )
                .filter(
                    func.to_tsvector("english", Chunk.content).match(ts_query)
                )
                .order_by(text("rank DESC"))
                .limit(top_k)
                .all()
            )
        except Exception as exc:
            logger.warning(f"FTS query failed (possibly malformed query '{ts_query}'): {exc}")
            return []

        search_results: list[dict] = []
        for row in results:
            # Look up document title
            doc_title = ""
            if row.metadata and isinstance(row.metadata, dict):
                doc_title = row.metadata.get("document_title", "")
            if not doc_title:
                doc = self.db.query(Document.title).filter(Document.id == row.doc_id).first()
                doc_title = doc.title if doc else f"Document #{row.doc_id}"

            search_results.append({
                "chunk_id": row.id,
                "chroma_id": row.chroma_id,
                "content": row.content,
                "doc_id": row.doc_id,
                "document_title": doc_title,
                "chunk_index": row.chunk_index,
                "token_count": row.token_count,
                "score": float(row.rank) if row.rank else 0.0,
                "source": "keyword",
            })

        logger.info(f"Keyword search returned {len(search_results)} results")
        return search_results
