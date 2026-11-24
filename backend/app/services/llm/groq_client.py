"""Groq LLM Client for M2.4 Summary Service.

Calls Groq's OpenAI-compatible chat completions API with JSON mode,
temperature control, timeout handling, and 429 Retry-After parsing.
"""

import json
import logging
from typing import Any
import httpx

from app.core.config import get_settings
from app.services.llm.client_interface import LlmCallResult, LlmClient

logger = logging.getLogger(__name__)


class GroqClient(LlmClient):
    """Client for Groq cloud API."""

    def __init__(self, api_key: str | None = None, model: str | None = None):
        settings = get_settings()
        self.api_key = api_key or settings.GROQ_API_KEY
        self.model = model or settings.GROQ_MODEL
        self.endpoint = "https://api.groq.com/openai/v1/chat/completions"

    async def generate_json(
        self,
        prompt: str,
        system_prompt: str,
        temperature: float = 0.1,
        max_tokens: int = 2048,
    ) -> LlmCallResult:
        if not self.api_key:
            raise ValueError("GROQ_API_KEY is not configured")

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        payload: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt},
            ],
            "temperature": temperature,
            "max_tokens": max_tokens,
            "response_format": {"type": "json_object"},
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            try:
                resp = await client.post(self.endpoint, headers=headers, json=payload)
            except httpx.TimeoutException:
                raise TimeoutError("Groq API request timed out after 30 seconds")
            except Exception as e:
                raise RuntimeError(f"Network error calling Groq API: {str(e)}")

            if resp.status_code == 429:
                retry_after = resp.headers.get("retry-after", "10")
                raise RuntimeError(f"Groq rate limit exceeded (429). Retry after {retry_after} seconds.")

            if resp.status_code != 200:
                raise RuntimeError(f"Groq API returned HTTP {resp.status_code}: {resp.text}")

            data = resp.json()
            choice = data.get("choices", [{}])[0]
            raw_content = choice.get("message", {}).get("content", "{}")
            usage = data.get("usage", {})

            parsed: dict[str, Any] | None = None
            try:
                parsed = json.loads(raw_content)
            except Exception as ex:
                logger.warning("Failed to parse Groq response as JSON: %s", ex)

            return LlmCallResult(
                raw_text=raw_content,
                parsed_json=parsed,
                prompt_tokens=usage.get("prompt_tokens", 0),
                completion_tokens=usage.get("completion_tokens", 0),
                total_tokens=usage.get("total_tokens", 0),
                model_id=self.model,
                source="groq",
            )

