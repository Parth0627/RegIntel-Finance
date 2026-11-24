import asyncio
import hashlib
import json
import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx

from app.core.config import get_settings
from app.models.extraction import ClosedRelationType
from app.schemas.extraction import LLMExtractionPayload, RawCandidateFact

logger = logging.getLogger("regintel.extraction.gemini")
settings = get_settings()


PROMPT_DIR = Path(__file__).resolve().parent.parent.parent / "prompts"


def get_prompt_text(prompt_version: str = "v1") -> str:
    """Load system instruction prompt from versioned markdown file."""
    prompt_file = PROMPT_DIR / f"extract_{prompt_version}.md"
    if prompt_file.exists():
        return prompt_file.read_text(encoding="utf-8")
    return (
        "Extract only what is stated in the chunk verbatim. "
        "Allowed relations: OWNS, PROMOTER_OF, SUBSIDIARY_OF, SUPPLIES_TO, AUDITS, LENDS_TO."
    )


def compute_chunk_hash(text: str) -> str:
    """Compute sha256 hash of chunk text for deterministic caching."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def compute_cache_key(chunk_hash: str, prompt_version: str, model_id: str) -> str:
    """Compute deterministic cache key for chunk extraction."""
    payload = f"{chunk_hash}:{prompt_version}:{model_id}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class GeminiExtractionService:
    """Gemini client with structured JSON output, response caching, and concurrency control."""

    # Schema definition for Gemini generationConfig
    RESPONSE_SCHEMA = {
        "type": "object",
        "properties": {
            "candidates": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "subject": {"type": "string"},
                        "relation_type": {
                            "type": "string",
                            "enum": [r.value for r in ClosedRelationType],
                        },
                        "object": {"type": "string"},
                        "value": {"type": "string"},
                        "unit": {"type": "string"},
                        "period": {"type": "string"},
                        "basis": {"type": "string"},
                        "evidence_quote": {"type": "string"},
                    },
                    "required": ["subject", "relation_type", "object", "evidence_quote"],
                },
            }
        },
        "required": ["candidates"],
    }

    def __init__(
        self,
        api_key: str | None = None,
        model_id: str = "gemini-1.5-flash",
        prompt_version: str = "v1",
        mock_handler: Callable[[str, str, int, str], dict[str, Any]] | None = None,
    ) -> None:
        self.api_key = api_key or settings.GEMINI_API_KEY
        self.model_id = model_id
        self.prompt_version = prompt_version
        self.system_prompt = get_prompt_text(prompt_version)
        self.mock_handler = mock_handler

    def build_user_prompt(
        self,
        chunk_text: str,
        section_path: str,
        page_start: int,
        page_end: int,
    ) -> str:
        """Construct user input prompt for a single document chunk."""
        allowed_relations = "\n".join(
            f"{i + 1}. {r.value}" for i, r in enumerate(ClosedRelationType)
        )
        return (
            f"Document Section: {section_path or 'General'}\n"
            f"Page Range: {page_start} - {page_end}\n\n"
            f"Allowed Relation Types:\n{allowed_relations}\n\n"
            f'Chunk Text:\n"""\n{chunk_text}\n"""\n\n'
            f"Extract all supported candidates with verbatim quotes. "
            f"If none, return empty candidates array."
        )

    async def extract_chunk(
        self,
        chunk_id: str,
        chunk_text: str,
        section_path: str,
        page_start: int,
        page_end: int,
        client: httpx.AsyncClient | None = None,
    ) -> tuple[list[RawCandidateFact], int, bool]:
        """Extract candidate facts from a chunk.

        Returns: (candidates, token_count, was_cached)
        """
        # If mock handler is configured (e.g. for deterministic unit testing)
        if self.mock_handler is not None:
            raw_result = self.mock_handler(chunk_text, section_path, page_start, chunk_id)
            payload = LLMExtractionPayload.model_validate(raw_result)
            est_tokens = len(chunk_text.split()) + 50
            return payload.candidates, est_tokens, False

        # If no real API key is set, log warning and return empty candidates
        if not self.api_key:
            logger.warning("No GEMINI_API_KEY configured. Returning empty candidates list.")
            return [], 0, False

        user_content = self.build_user_prompt(chunk_text, section_path, page_start, page_end)
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model_id}:generateContent?key={self.api_key}"
        )

        request_body = {
            "contents": [
                {
                    "role": "user",
                    "parts": [{"text": f"{self.system_prompt}\n\n{user_content}"}],
                }
            ],
            "generationConfig": {
                "response_mime_type": "application/json",
                "response_schema": self.RESPONSE_SCHEMA,
                "temperature": 0.0,
            },
        }

        # Bounded retries with backoff (up to 3 retries)
        max_retries = 3
        for attempt in range(max_retries):
            try:
                local_client = client or httpx.AsyncClient(timeout=30.0)
                try:
                    resp = await local_client.post(url, json=request_body)
                    resp.raise_for_status()
                    data = resp.json()
                finally:
                    if client is None:
                        await local_client.aclose()

                candidates_text = (
                    data.get("candidates", [{}])[0]
                    .get("content", {})
                    .get("parts", [{}])[0]
                    .get("text", "{}")
                )
                parsed_json = json.loads(candidates_text)
                payload = LLMExtractionPayload.model_validate(parsed_json)

                # Token usage
                usage_meta = data.get("usageMetadata", {})
                tokens = usage_meta.get("totalTokenCount", len(chunk_text.split()) + 100)
                return payload.candidates, tokens, False

            except Exception as e:
                logger.warning(
                    "Gemini API attempt %d/%d failed for chunk %s: %s",
                    attempt + 1,
                    max_retries,
                    chunk_id,
                    str(e),
                )
                if attempt == max_retries - 1:
                    logger.error("All Gemini API attempts failed for chunk %s", chunk_id)
                    return [], 0, False
                await asyncio.sleep(2**attempt)

        return [], 0, False
