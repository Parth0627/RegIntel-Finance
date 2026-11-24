"""Interface for LLM summary generation clients."""

from abc import ABC, abstractmethod
from typing import Any
from pydantic import BaseModel


class LlmCallResult(BaseModel):
    raw_text: str
    parsed_json: dict[str, Any] | None = None
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    model_id: str = ""
    source: str = ""


class LlmClient(ABC):
    """Abstract base class for LLM providers."""

    @abstractmethod
    async def generate_json(
        self,
        prompt: str,
        system_prompt: str,
        temperature: float = 0.1,
        max_tokens: int = 2048,
    ) -> LlmCallResult:
        """Generates a JSON response from the LLM."""
        pass

