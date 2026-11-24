"""Gemini LLM Client for M2.4 Summary Service (Fallback).

Uses Google Gemini API with JSON mode and low temperature.
"""

import json
import logging
from typing import Any
import httpx

from app.core.config import get_settings
from app.services.llm.client_interface import LlmCallResult, LlmClient

logger = logging.getLogger(__name__)


class GeminiClient(LlmClient):
    """Client for Google Gemini API."""

    def __init__(self, api_key: str | None = None, model: str | None = None):
        settings = get_settings()
        self.api_key = api_key or settings.GEMINI_API_KEY
        self.model = model or settings.GEMINI_MODEL
        self.base_url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"

    async def generate_json(
        self,
        prompt: str,
        system_prompt: str,
        temperature: float = 0.1,
        max_tokens: int = 2048,
    ) -> LlmCallResult:
        if not self.api_key:
            raise ValueError("GEMINI_API_KEY is not configured")

        url = f"{self.base_url}?key={self.api_key}"
        headers = {"Content-Type": "application/json"}

        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": temperature,
                "maxOutputTokens": max_tokens,
                "responseMimeType": "application/json",
            },
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            try:
                resp = await client.post(url, headers=headers, json=payload)
            except Exception as e:
                raise RuntimeError(f"Network error calling Gemini API: {str(e)}")

            if resp.status_code != 200:
                raise RuntimeError(f"Gemini API returned HTTP {resp.status_code}: {resp.text}")

            data = resp.json()
            candidates = data.get("candidates", [{}])
            parts = candidates[0].get("content", {}).get("parts", [{}])
            raw_content = parts[0].get("text", "{}")
            usage = data.get("usageMetadata", {})

            parsed: dict[str, Any] | None = None
            try:
                parsed = json.loads(raw_content)
            except Exception as ex:
                logger.warning("Failed to parse Gemini response as JSON: %s", ex)

            return LlmCallResult(
                raw_text=raw_content,
                parsed_json=parsed,
                prompt_tokens=usage.get("promptTokenCount", 0),
                completion_tokens=usage.get("candidatesTokenCount", 0),
                total_tokens=usage.get("totalTokenCount", 0),
                model_id=self.model,
                source="gemini",
            )

