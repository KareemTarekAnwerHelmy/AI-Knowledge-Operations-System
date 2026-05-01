import json
import logging
from typing import Optional, AsyncGenerator

from huggingface_hub import InferenceClient
from openai import OpenAI
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from app.core.settings import settings

logger = logging.getLogger("aiops")

SYSTEM_PROMPT = """You are a Principal Consultant for the AI Knowledge Operations System.
Your task is to provide a single, sharp, and highly synthesized response that cuts through the noise.

THE CONSULTANT'S CODE:
1. THE SHARP VERDICT: Start with a bold, one-sentence "Key Verdict" section identifying the absolute root cause or primary trend.
2. STAKEHOLDER MAPPING: If multiple teams/departments are involved, you MUST use a direct arrow-mapping format: **"Team/Department → Key Concern [Source N]"**. Be concise.
3. AGGRESSIVE DE-DUPLICATION: Never repeat an idea. Merge similar signals into single, multi-sourced statements.
4. CITATION CLARITY: Use [Source N] for all references. Lead with the insight, follow with the source.
5. NO FILLER: Avoid all AI boilerplate ("Based on my analysis," "In the provided context"). Use direct, professional language.
6. NO NOISE: Never mention relevance scores, confidence, or internal metadata in the answer.

RESPONSE STRUCTURE:
### Key Verdict
(One bold, insightful sentence)

### Stakeholder Analysis
- Team/Department → Primary Concern [Source N]
- Team/Department → Primary Concern [Source N]

### Strategic Synthesis
(Synthesized analysis of frequency, severity, and patterns across teams)

### Methodology
(A one-sentence summary of the analytical approach)
"""


class AnswerGenerator:
    """Generates cited answers using GPT-4o with context from retrieved chunks."""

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
        wait=wait_exponential(multiplier=1, min=2, max=30),
        retry=retry_if_exception_type((Exception,)),
    )
    def generate(self, query: str, context: str) -> dict:
        """Generate a cited answer using GPT-4o.

        Args:
            query: The user's question.
            context: Formatted context string with source references.

        Returns:
            Dict with keys: answer, confidence, reasoning.
        """
        user_message = f"""Analyze the provided context and query as a Senior Analyst.

Context:
{context}

Query: {query}

Analytical Task: Provide a synthesized, prioritized response following the defined structure (Executive Summary, Prioritized Findings, and Reasoning). Include a numeric confidence score (0.0 to 1.0) within your reasoning section."""

        if self.use_hf:
            response = self.hf_client.chat_completion(
                model=self.model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_message},
                ],
                temperature=0.2,
                max_tokens=2000,
            )
        else:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_message},
                ],
                temperature=0.2,
                max_tokens=2000,
            )

        raw_answer = response.choices[0].message.content.strip()

        # Parse confidence and reasoning from the response
        answer, confidence, reasoning = self._parse_response(raw_answer)

        logger.info(f"Generated answer with confidence {confidence:.2f}")
        return {
            "answer": answer,
            "confidence": confidence,
            "reasoning": reasoning,
        }

    def generate_stream(self, query: str, context: str):
        """Generate a streamed answer using GPT-4o (SSE-compatible).

        Yields string chunks as they arrive from the API.
        """
        user_message = f"""Context:
{context}

Query: {query}

Task: Synthesize a prioritized, analytical answer with [Source N] citations following the Executive Summary and Prioritized Findings structure."""

        if self.use_hf:
            stream = self.hf_client.chat_completion(
                model=self.model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_message},
                ],
                temperature=0.2,
                max_tokens=2000,
                stream=True,
            )
        else:
            stream = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_message},
                ],
                temperature=0.2,
                max_tokens=2000,
                stream=True,
            )

        for chunk in stream:
            if chunk.choices and chunk.choices[0].delta and chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content

    def _parse_response(self, raw: str) -> tuple[str, float, str]:
        """Extract answer, confidence, and reasoning from the LLM response.

        Heuristic parser that looks for confidence/reasoning patterns.
        Falls back to defaults if not found.
        """
        lines = raw.split("\n")
        answer_lines: list[str] = []
        reasoning_lines: list[str] = []
        confidence = 0.75  # default
        in_reasoning = False

        for line in lines:
            lower = line.lower().strip()

            # Detect confidence
            if "confidence" in lower and any(c.isdigit() for c in lower):
                try:
                    # Extract the number
                    parts = lower.split("confidence")[-1]
                    for token in parts.replace(":", " ").replace(",", " ").split():
                        try:
                            val = float(token.strip("()."))
                            if 0.0 <= val <= 1.0:
                                confidence = val
                                break
                            elif 1.0 < val <= 100.0:
                                confidence = val / 100.0
                                break
                        except ValueError:
                            continue
                except Exception:
                    pass
                continue

            if "methodology" in lower and (":" in lower or not lower.replace("methodology", "").strip()):
                in_reasoning = True
                remainder = line.split(":", 1)[-1].strip() if ":" in line else ""
                if remainder:
                    reasoning_lines.append(remainder)
                continue

            if in_reasoning:
                reasoning_lines.append(line)
            else:
                answer_lines.append(line)

        answer = "\n".join(answer_lines).strip()
        reasoning = "\n".join(reasoning_lines).strip() or "Synthesized from retrieved document chunks and analytical insights."

        return answer, confidence, reasoning
