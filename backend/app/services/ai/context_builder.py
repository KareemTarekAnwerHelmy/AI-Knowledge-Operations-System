import logging

logger = logging.getLogger("aiops")

MAX_CONTEXT_TOKENS = 6000


class ContextBuilder:
    """Builds a structured context string from retrieved chunks for the LLM prompt."""

    def build(self, results: list[dict], query: str) -> str:
        """Build a context string from retrieved chunks.

        Formats each chunk with its source metadata for the LLM to cite.

        Args:
            results: List of retrieval result dicts (from RetrievalService).
            query: The original user query (for reference).

        Returns:
            Formatted context string with numbered source references.
        """
        if not results:
            return "No relevant documents were found for this query."

        context_parts: list[str] = []
        total_tokens = 0

        for i, result in enumerate(results):
            doc_title = result.get("document_title", "Unknown Document")
            chunk_index = result.get("chunk_index", "?")
            score = result.get("rrf_score", result.get("score", 0.0))
            content = result.get("content", "")
            token_count = result.get("token_count", len(content.split()))

            # Stop if we'd exceed the token budget
            if total_tokens + token_count > MAX_CONTEXT_TOKENS:
                logger.info(f"Context builder: stopping at {i} chunks (token budget reached)")
                break

            source_ref = (
                f"[Source {i + 1}] Document: \"{doc_title}\" | "
                f"Chunk: {chunk_index} | Relevance: {score:.2f}\n"
                f"{content}"
            )
            context_parts.append(source_ref)
            total_tokens += token_count

        context = "\n\n---\n\n".join(context_parts)
        logger.info(f"Built context from {len(context_parts)} chunks (~{total_tokens} tokens)")
        return context
