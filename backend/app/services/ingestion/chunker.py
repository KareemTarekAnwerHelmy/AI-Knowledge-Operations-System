import logging
import re
from dataclasses import dataclass

import tiktoken

logger = logging.getLogger("aiops")

ENCODING = tiktoken.encoding_for_model("text-embedding-3-small")


@dataclass
class TextChunk:
    """A single chunk of text with metadata."""
    content: str
    chunk_index: int
    token_count: int


class SentenceAwareChunker:
    """Splits text into overlapping, sentence-aware chunks.

    Strategy:
    1. Split text into sentences.
    2. Accumulate sentences until the token budget (chunk_size) is reached.
    3. On overflow, emit the current chunk and rewind by overlap tokens.
    4. Ensures no sentence is split mid-word.
    """

    def __init__(self, chunk_size: int = 512, overlap: int = 50):
        self.chunk_size = chunk_size
        self.overlap = overlap

    def chunk(self, text: str) -> list[TextChunk]:
        """Split text into sentence-aware chunks with overlap.

        Args:
            text: Raw text to split.

        Returns:
            Ordered list of TextChunk objects.
        """
        if not text.strip():
            return []

        sentences = self._split_sentences(text)
        chunks: list[TextChunk] = []
        current_sentences: list[str] = []
        current_tokens = 0
        chunk_index = 0

        for sentence in sentences:
            sentence_tokens = self._count_tokens(sentence)

            # If a single sentence exceeds chunk_size, force-split it
            if sentence_tokens > self.chunk_size:
                # Flush current buffer first
                if current_sentences:
                    chunk_text = " ".join(current_sentences)
                    chunks.append(TextChunk(
                        content=chunk_text.strip(),
                        chunk_index=chunk_index,
                        token_count=self._count_tokens(chunk_text),
                    ))
                    chunk_index += 1
                    current_sentences = []
                    current_tokens = 0

                # Force-split the oversized sentence by tokens
                forced = self._force_split(sentence, chunk_index)
                for fc in forced:
                    chunks.append(fc)
                    chunk_index += 1
                continue

            # Check if adding this sentence exceeds the budget
            if current_tokens + sentence_tokens > self.chunk_size and current_sentences:
                chunk_text = " ".join(current_sentences)
                chunks.append(TextChunk(
                    content=chunk_text.strip(),
                    chunk_index=chunk_index,
                    token_count=self._count_tokens(chunk_text),
                ))
                chunk_index += 1

                # Rewind for overlap: keep trailing sentences that fit in overlap budget
                overlap_sentences: list[str] = []
                overlap_tokens = 0
                for s in reversed(current_sentences):
                    s_tokens = self._count_tokens(s)
                    if overlap_tokens + s_tokens > self.overlap:
                        break
                    overlap_sentences.insert(0, s)
                    overlap_tokens += s_tokens

                current_sentences = overlap_sentences
                current_tokens = overlap_tokens

            current_sentences.append(sentence)
            current_tokens += sentence_tokens

        # Flush remaining sentences
        if current_sentences:
            chunk_text = " ".join(current_sentences)
            chunks.append(TextChunk(
                content=chunk_text.strip(),
                chunk_index=chunk_index,
                token_count=self._count_tokens(chunk_text),
            ))

        logger.info(f"Chunked text into {len(chunks)} chunks (size={self.chunk_size}, overlap={self.overlap})")
        return chunks

    def _split_sentences(self, text: str) -> list[str]:
        """Split text into sentences using regex heuristics."""
        # Normalize whitespace
        text = re.sub(r"\s+", " ", text).strip()
        # Split on sentence-ending punctuation followed by space and uppercase
        parts = re.split(r"(?<=[.!?])\s+(?=[A-Z])", text)
        # Filter out empty strings
        return [p.strip() for p in parts if p.strip()]

    def _count_tokens(self, text: str) -> int:
        """Count tokens using the tiktoken encoding."""
        return len(ENCODING.encode(text))

    def _force_split(self, text: str, start_index: int) -> list[TextChunk]:
        """Force-split an oversized sentence by token boundaries."""
        tokens = ENCODING.encode(text)
        chunks: list[TextChunk] = []
        idx = start_index

        for i in range(0, len(tokens), self.chunk_size):
            slice_tokens = tokens[i : i + self.chunk_size]
            chunk_text = ENCODING.decode(slice_tokens)
            chunks.append(TextChunk(
                content=chunk_text.strip(),
                chunk_index=idx,
                token_count=len(slice_tokens),
            ))
            idx += 1

        return chunks
