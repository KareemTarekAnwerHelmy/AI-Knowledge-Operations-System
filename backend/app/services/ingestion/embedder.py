import logging
from typing import Optional

from huggingface_hub import InferenceClient
from openai import OpenAI
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from app.core.settings import settings

logger = logging.getLogger("aiops")

MODEL = "text-embedding-3-small"
HF_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
BATCH_SIZE = 100
# OpenAI dimensions = 1536, HF dimensions = 384


class EmbeddingService:
    """Generates embeddings using OpenAI's text-embedding-3-small model with batching and retry."""

    def __init__(self, api_key: Optional[str] = None):
        self.use_hf = bool(settings.HF_TOKEN)
        if self.use_hf:
            self.hf_client = InferenceClient(api_key=settings.HF_TOKEN)
        else:
            self.client = OpenAI(api_key=api_key or settings.OPENAI_API_KEY)

    @retry(
        stop=stop_after_attempt(5),
        wait=wait_exponential(multiplier=1, min=2, max=60),
        retry=retry_if_exception_type((Exception,)),
        before_sleep=lambda retry_state: logger.warning(
            f"Embedding API retry {retry_state.attempt_number}/5 after error: {retry_state.outcome.exception()}"
        ),
    )
    def _embed_batch(self, texts: list[str]) -> list[list[float]]:
        """Embed a single batch of texts with retry and exponential backoff."""
        if self.use_hf:
            # InferenceClient.feature_extraction handles batches automatically
            embeddings = self.hf_client.feature_extraction(
                model=HF_MODEL,
                text=texts
            )
            # result is a numpy array or list
            if hasattr(embeddings, "tolist"):
                return embeddings.tolist()
            return embeddings
        else:
            response = self.client.embeddings.create(
                model=MODEL,
                input=texts,
            )
            return [item.embedding for item in response.data]

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Embed a list of texts, automatically batching in groups of 100.

        Args:
            texts: List of text strings to embed.

        Returns:
            List of embedding vectors (each a list of floats).
        """
        if not texts:
            return []

        all_embeddings: list[list[float]] = []

        for i in range(0, len(texts), BATCH_SIZE):
            batch = texts[i : i + BATCH_SIZE]
            logger.info(f"Embedding batch {i // BATCH_SIZE + 1} ({len(batch)} texts)")
            batch_embeddings = self._embed_batch(batch)
            all_embeddings.extend(batch_embeddings)

        logger.info(f"Embedded {len(all_embeddings)} texts total")
        return all_embeddings

    def embed_single(self, text: str) -> list[float]:
        """Embed a single text string."""
        result = self.embed([text])
        return result[0]
