import logging
from typing import Optional

from sqlalchemy.orm import Session

from app.services.ai.query_rewriter import QueryRewriter
from app.services.ai.context_builder import ContextBuilder
from app.services.ai.generator import AnswerGenerator
from app.services.retrieval.service import RetrievalService
from app.schemas.query import QueryResponse, SourceReference

logger = logging.getLogger("aiops")


class AIQueryService:
    """Orchestrates the full RAG query pipeline:
    rewrite → retrieve → build context → generate answer."""

    def __init__(self, db: Session, api_key: Optional[str] = None):
        self.db = db
        self.rewriter = QueryRewriter(api_key=api_key)
        self.retrieval = RetrievalService(db=db, api_key=api_key)
        self.context_builder = ContextBuilder()
        self.generator = AnswerGenerator(api_key=api_key)

    def query(
        self,
        question: str,
        top_k: int = 10,
        score_threshold: float = 0.7,
    ) -> QueryResponse:
        """Execute the full RAG pipeline.

        Steps:
        1. Rewrite the query for better retrieval
        2. Hybrid retrieval (vector + keyword + RRF)
        3. Build context from top results
        4. Generate cited answer via GPT-4o
        5. Package response with sources

        Args:
            question: User's natural language question.
            top_k: Number of final context chunks to use.
            score_threshold: Minimum RRF score for inclusion.

        Returns:
            QueryResponse with answer, sources, confidence, reasoning.
        """
        logger.info(f"RAG pipeline started for: {question[:100]}...")

        # Step 1: Rewrite query
        try:
            rewritten = self.rewriter.rewrite(question)
        except Exception:
            logger.warning("Query rewrite failed, using original query")
            rewritten = question

        # Step 2: Hybrid retrieval
        results = self.retrieval.retrieve(
            query=rewritten,
            top_k=top_k,
            score_threshold=score_threshold,
        )

        # Step 3: Build context
        context = self.context_builder.build(results, question)

        # Step 3.5: Inject pre-calculated insights if relevant
        # Combine document chunks and insights into a single source list for the LLM
        num_docs = len(results)
        insights_context = self._fetch_relevant_insights(question, start_index=num_docs + 1)
        if insights_context:
            context = f"{context}\n\n---\n\n{insights_context}"

        # Step 4: Generate answer
        generation = self.generator.generate(question, context)

        # Step 5: Package sources
        sources: list[SourceReference] = []
        for result in results:
            sources.append(SourceReference(
                chunk_id=result.get("chunk_id", 0),
                document_id=result.get("doc_id", 0),
                document_title=result.get("document_title", "Unknown"),
                content_preview=result.get("content", "")[:200],
                relevance_score=result.get("rrf_score", result.get("score", 0.0)),
                chunk_index=result.get("chunk_index", 0),
            ))

        response = QueryResponse(
            answer=generation["answer"],
            sources=sources,
            confidence=generation["confidence"],
            reasoning=generation["reasoning"],
            rewritten_query=rewritten if rewritten != question else None,
        )

        logger.info(f"RAG pipeline complete: {len(sources)} sources, confidence={response.confidence:.2f}")
        return response

    def query_stream(self, question: str, top_k: int = 10, score_threshold: float = 0.7):
        """Execute RAG pipeline with streaming answer generation.

        Yields:
            String chunks of the answer as they arrive.
        """
        # Rewrite
        try:
            rewritten = self.rewriter.rewrite(question)
        except Exception:
            rewritten = question

        # Retrieve
        results = self.retrieval.retrieve(query=rewritten, top_k=top_k, score_threshold=score_threshold)

        # Build context
        context = self.context_builder.build(results, question)
        
        # Inject pre-calculated insights
        num_docs = len(results)
        insights_context = self._fetch_relevant_insights(question, start_index=num_docs + 1)
        if insights_context:
            context = f"{context}\n\n---\n\n{insights_context}"

        # Stream answer
        yield from self.generator.generate_stream(question, context)


    def _fetch_relevant_insights(self, question: str, start_index: int = 1) -> str:
        """Fetch pre-generated insights that match keywords in the question."""
        from app.models.insight import Insight
        from sqlalchemy import or_
        
        # Simple keyword matching for relevance
        keywords = [word for word in question.lower().split() if len(word) > 3]
        if not keywords:
            return ""
            
        try:
            filters = [Insight.summary.ilike(f"%{kw}%") for kw in keywords]
            insights = (
                self.db.query(Insight)
                .filter(Insight.is_dismissed == False)
                .filter(or_(*filters))
                .limit(3)
                .all()
            )
            
            if not insights:
                return ""
                
            parts = ["--- ADDITIONAL ANALYTICAL SOURCES ---"]
            for i, ins in enumerate(insights):
                ins_type = ins.type.value if hasattr(ins.type, 'value') else ins.type
                # Unified source labeling: [Source N]
                parts.append(f"[Source {start_index + i}] Type: {ins_type} | Severity: {ins.severity}\nContent: {ins.summary}")
                
            return "\n\n".join(parts)
        except Exception as exc:
            logger.warning(f"Failed to fetch relevant insights: {exc}")
            return ""
