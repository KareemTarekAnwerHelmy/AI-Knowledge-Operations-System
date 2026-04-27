import logging
from collections import defaultdict

logger = logging.getLogger("aiops")


class ReciprocalRankFusion:
    """Merges results from multiple retrieval sources using Reciprocal Rank Fusion (RRF).

    RRF score = sum over all sources of: 1 / (k + rank_in_source)
    where k is a constant (default 60) that dampens the effect of high rankings.
    """

    def __init__(self, k: int = 60):
        self.k = k

    def fuse(
        self,
        vector_results: list[dict],
        keyword_results: list[dict],
        score_threshold: float = 0.7,
        top_k: int = 5,
    ) -> list[dict]:
        """Merge vector and keyword search results using RRF.

        Args:
            vector_results: Results from vector (semantic) search.
            keyword_results: Results from keyword (FTS) search.
            score_threshold: Minimum normalized score to include.
            top_k: Maximum number of final results.

        Returns:
            Merged, deduplicated, and sorted list of results.
        """
        scores: dict[str, float] = defaultdict(float)
        result_map: dict[str, dict] = {}

        # Score vector results
        for rank, result in enumerate(vector_results):
            key = result.get("chroma_id", f"v_{rank}")
            scores[key] += 1.0 / (self.k + rank + 1)
            if key not in result_map:
                result_map[key] = result

        # Score keyword results
        for rank, result in enumerate(keyword_results):
            key = result.get("chroma_id", f"k_{rank}")
            scores[key] += 1.0 / (self.k + rank + 1)
            if key not in result_map:
                result_map[key] = result

        # Normalize scores to 0-1 range
        max_score = max(scores.values()) if scores else 1.0
        normalized: list[dict] = []
        for key, score in scores.items():
            norm_score = score / max_score if max_score > 0 else 0.0
            if norm_score >= score_threshold:
                result = result_map[key].copy()
                result["rrf_score"] = norm_score
                normalized.append(result)

        # Sort by RRF score descending and take top_k
        normalized.sort(key=lambda x: x["rrf_score"], reverse=True)
        fused = normalized[:top_k]

        logger.info(
            f"RRF fusion: {len(vector_results)} vector + {len(keyword_results)} keyword "
            f"→ {len(normalized)} above threshold → {len(fused)} final results"
        )
        return fused
