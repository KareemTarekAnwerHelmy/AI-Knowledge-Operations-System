import logging
from typing import Optional
from datetime import datetime, timedelta

from huggingface_hub import InferenceClient
from openai import OpenAI
from sqlalchemy.orm import Session
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from app.core.settings import settings
from app.models.chunk import Chunk
from app.models.insight import Insight, InsightType

logger = logging.getLogger("aiops")

INSIGHT_SYSTEM_PROMPT = """You are an expert knowledge analyst. Analyze the following document chunks and identify actionable insights.

For each insight, classify it as one of:
- frequent_issue: A problem or concern that appears repeatedly across documents
- conflict: Contradictory information found between different sources
- gap: Missing information or knowledge gaps identified
- decision: Important decisions or patterns that should be highlighted

Return your analysis as a JSON array of objects with these fields:
- type: one of "frequent_issue", "conflict", "gap", "decision"
- summary: A clear, actionable 1-2 sentence summary
- severity: "low", "medium", or "high"
- evidence: An object with "chunk_ids" (list of relevant chunk indices) and "explanation" (brief explanation)

Return ONLY valid JSON array. No markdown, no explanation outside the JSON."""


class InsightService:
    """Generates proactive AI insights by analyzing recent document chunks."""

    def __init__(self, db: Session, api_key: Optional[str] = None):
        self.db = db
        if settings.HF_TOKEN:
            self.hf_client = InferenceClient(api_key=settings.HF_TOKEN)
            self.model = "meta-llama/Meta-Llama-3-8B-Instruct"
            self.use_hf = True
        else:
            self.client = OpenAI(api_key=api_key or settings.OPENAI_API_KEY)
            self.model = "gpt-4o"
            self.use_hf = False

    def generate(self, hours_lookback: int = 24) -> int:
        """Generate insights from recent chunks.

        Args:
            hours_lookback: How far back to look for chunks (default 24 hours, but scheduled every 6h).

        Returns:
            Number of insights generated.
        """
        # Fetch recent chunks (we use document created_at since chunks don't have timestamps)
        from app.models.document import Document
        cutoff = datetime.utcnow() - timedelta(hours=hours_lookback)

        recent_docs = (
            self.db.query(Document)
            .filter(Document.created_at >= cutoff)
            .all()
        )

        if not recent_docs:
            logger.info("No recent documents found for insight generation")
            return 0

        doc_ids = [d.id for d in recent_docs]
        chunks = (
            self.db.query(Chunk)
            .filter(Chunk.doc_id.in_(doc_ids))
            .order_by(Chunk.doc_id, Chunk.chunk_index)
            .limit(200)
            .all()
        )

        if len(chunks) < 5:
            logger.info(f"Too few chunks ({len(chunks)}) for meaningful insight generation")
            return 0

        # Build analysis context
        analysis_text = self._build_analysis_context(chunks)

        # Generate insights via LLM
        raw_insights = self._extract_insights(analysis_text)

        # Store insights
        count = self._store_insights(raw_insights)

        logger.info(f"Generated {count} new insights from {len(chunks)} chunks")
        return count

    def _build_analysis_context(self, chunks: list[Chunk]) -> str:
        """Build a text block for the LLM to analyze."""
        parts: list[str] = []
        for chunk in chunks[:100]:  # Cap at 100 chunks to fit context window
            doc_title = ""
            if chunk.metadata and isinstance(chunk.metadata, dict):
                doc_title = chunk.metadata.get("document_title", f"Doc #{chunk.doc_id}")
            parts.append(
                f"[Chunk {chunk.id} from '{doc_title}' index={chunk.chunk_index}]\n{chunk.content}"
            )
        return "\n\n---\n\n".join(parts)

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        retry=retry_if_exception_type((Exception,)),
    )
    def _extract_insights(self, analysis_text: str) -> list[dict]:
        """Use GPT-4o to extract insights from chunk text."""
        if self.use_hf:
            response = self.hf_client.chat_completion(
                model=self.model,
                messages=[
                    {"role": "system", "content": INSIGHT_SYSTEM_PROMPT},
                    {"role": "user", "content": analysis_text},
                ],
                temperature=0.3,
                max_tokens=3000,
            )
        else:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": INSIGHT_SYSTEM_PROMPT},
                    {"role": "user", "content": analysis_text},
                ],
                temperature=0.3,
                max_tokens=3000,
            )

        raw = response.choices[0].message.content.strip()

        # Strip markdown fences if present
        if raw.startswith("```"):
            lines = raw.split("\n")
            raw = "\n".join(lines[1:-1]) if lines[-1].strip() == "```" else "\n".join(lines[1:])

        import json
        try:
            insights = json.loads(raw)
            if not isinstance(insights, list):
                insights = [insights]
            return insights
        except json.JSONDecodeError as exc:
            logger.error(f"Failed to parse insights JSON: {exc}")
            return []

    def _store_insights(self, raw_insights: list[dict]) -> int:
        """Store parsed insights in the database."""
        count = 0
        for item in raw_insights:
            try:
                insight_type = item.get("type", "gap")
                if insight_type not in [t.value for t in InsightType]:
                    continue

                insight = Insight(
                    type=InsightType(insight_type),
                    summary=item.get("summary", "No summary provided"),
                    evidence=item.get("evidence"),
                    severity=item.get("severity", "medium"),
                    is_dismissed=False,
                )
                self.db.add(insight)
                count += 1
            except Exception as exc:
                logger.warning(f"Failed to store insight: {exc}")
                continue

        self.db.commit()
        return count
