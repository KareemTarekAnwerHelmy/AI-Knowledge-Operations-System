import logging
from typing import Optional

import chromadb

from app.core.settings import settings
from app.services.ingestion.embedder import EmbeddingService

logger = logging.getLogger("aiops")

COLLECTION_NAME = "knowledge_chunks"


class VectorSearchService:
    """Performs vector similarity search against ChromaDB."""

    def __init__(self, api_key: Optional[str] = None):
        self.embedder = EmbeddingService(api_key=api_key)
        host = settings.CHROMA_URL.replace("http://", "").replace("https://", "").split(":")[0]
        port_str = settings.CHROMA_URL.replace("http://", "").replace("https://", "").split(":")
        port = int(port_str[1]) if len(port_str) > 1 else 8000
        self.client = chromadb.HttpClient(host=host, port=port)
        
        self.collection_name = "knowledge_chunks_hf" if settings.HF_TOKEN else "knowledge_chunks"
        self.collection = self.client.get_or_create_collection(
            name=self.collection_name,
            metadata={"hnsw:space": "cosine"},
        )

    def search(self, query: str, top_k: int = 10) -> list[dict]:
        """Embed the query and search ChromaDB for the top_k most similar chunks.

        Args:
            query: The search query string.
            top_k: Number of results to return.

        Returns:
            List of dicts with keys: chroma_id, content, metadata, distance, score.
        """
        query_embedding = self.embedder.embed_single(query)

        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            include=["documents", "metadatas", "distances"],
        )

        search_results: list[dict] = []
        if results and results["ids"] and results["ids"][0]:
            for i, chroma_id in enumerate(results["ids"][0]):
                distance = results["distances"][0][i] if results["distances"] else 0.0
                # ChromaDB cosine distance: 0 = identical, 2 = opposite
                # Convert to similarity score: 1 - (distance / 2)
                score = 1.0 - (distance / 2.0)
                search_results.append({
                    "chroma_id": chroma_id,
                    "content": results["documents"][0][i] if results["documents"] else "",
                    "metadata": results["metadatas"][0][i] if results["metadatas"] else {},
                    "distance": distance,
                    "score": score,
                    "source": "vector",
                })

        logger.info(f"Vector search returned {len(search_results)} results for query")
        return search_results
