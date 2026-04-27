import logging
from typing import Optional

from huggingface_hub import InferenceClient
from openai import OpenAI
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from app.core.settings import settings

logger = logging.getLogger("aiops")

REWRITE_SYSTEM_PROMPT = """You are a query rewriting assistant for a knowledge management system.
Your job is to take a user's question and rewrite it to be more effective for semantic search retrieval.

Rules:
1. Expand abbreviations and acronyms if clear from context.
2. Add relevant synonyms or related terms.
3. Make the query more specific and self-contained.
4. Preserve the original intent completely.
5. Return ONLY the rewritten query, nothing else.
6. If the query is already clear and specific, return it unchanged."""


class QueryRewriter:
    """Rewrites user queries to improve retrieval quality using GPT-4o."""

    def __init__(self, api_key: Optional[str] = None):
        if settings.HF_TOKEN:
            self.hf_client = InferenceClient(api_key=settings.HF_TOKEN)
            self.model = "meta-llama/Meta-Llama-3-8B-Instruct"
            self.use_hf = True
        else:
            self.client = OpenAI(api_key=api_key or settings.OPENAI_API_KEY)
            self.model = "gpt-4o"
            self.use_hf = False

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=15),
        retry=retry_if_exception_type((Exception,)),
    )
    def rewrite(self, query: str) -> str:
        """Rewrite a user query for better retrieval performance.

        Args:
            query: Original user question.

        Returns:
            Rewritten query optimized for semantic search.
        """
        try:
            if self.use_hf:
                response = self.hf_client.chat_completion(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": REWRITE_SYSTEM_PROMPT},
                        {"role": "user", "content": query},
                    ],
                    temperature=0.1,
                    max_tokens=200,
                )
            else:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": REWRITE_SYSTEM_PROMPT},
                        {"role": "user", "content": query},
                    ],
                    temperature=0.1,
                    max_tokens=200,
                )
            rewritten = response.choices[0].message.content.strip()
            logger.info(f"Query rewritten: '{query[:50]}...' → '{rewritten[:50]}...'")
            return rewritten
        except Exception as exc:
            logger.warning(f"Query rewrite failed, using original: {exc}")
            raise
