"""OpenAI-compatible LLM Provider implementation.

Supports OpenAI, Google Gemini OpenAI-compatible endpoint, vLLM, FastChat,
LocalAI, and any other server implementing the OpenAI chat completions specification.
"""

from __future__ import annotations

import logging
from typing import Any, Iterator

from openai import OpenAI, OpenAIError

from app.core.config import settings
from app.services.llm.base import ChatMessage, LLMProvider

logger = logging.getLogger(__name__)


class OpenAIProvider(LLMProvider):
    """LLM Provider communicating via OpenAI-compatible REST API."""

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        timeout: float = 30.0,
    ) -> None:
        self._api_key = api_key or settings.llm_api_key or "sk-dummy"
        self._base_url = (base_url or settings.llm_base_url or "https://api.openai.com/v1").rstrip("/") + "/"
        self._raw_model = model or settings.llm_model or "gpt-4o-mini"
        self._timeout = timeout

        # Normalize model for Google AI Studio OpenAI-compatible endpoint
        self._model = self._normalize_model_name(self._raw_model, self._base_url)

        self._client = OpenAI(
            api_key=self._api_key,
            base_url=self._base_url,
            timeout=self._timeout,
        )

    @staticmethod
    def _normalize_model_name(model: str, base_url: str) -> str:
        """Add 'models/' prefix when using Google AI Studio OpenAI endpoint if omitted."""
        if "generativelanguage.googleapis.com" in base_url:
            if not model.startswith("models/"):
                return f"models/{model}"
        return model

    @property
    def provider_name(self) -> str:
        return "openai"

    @property
    def model_name(self) -> str:
        return self._model

    def generate(
        self,
        messages: list[ChatMessage],
        temperature: float = 0.2,
        max_tokens: int | None = None,
        **kwargs: Any,
    ) -> str:
        """Generate a complete text response synchronously."""
        formatted_messages = [m.to_dict() for m in messages]
        try:
            response = self._client.chat.completions.create(
                model=self._model,
                messages=formatted_messages,  # type: ignore[arg-type]
                temperature=temperature,
                max_tokens=max_tokens,
                **kwargs,
            )
            choice = response.choices[0]
            return choice.message.content or ""
        except OpenAIError as e:
            logger.error("OpenAIProvider generate failed (model: %s): %s", self._model, e)
            raise

    def generate_stream(
        self,
        messages: list[ChatMessage],
        temperature: float = 0.2,
        max_tokens: int | None = None,
        **kwargs: Any,
    ) -> Iterator[str]:
        """Generate a streaming text response yielding token chunks."""
        formatted_messages = [m.to_dict() for m in messages]
        try:
            stream = self._client.chat.completions.create(
                model=self._model,
                messages=formatted_messages,  # type: ignore[arg-type]
                temperature=temperature,
                max_tokens=max_tokens,
                stream=True,
                **kwargs,
            )
            for chunk in stream:
                if chunk.choices and chunk.choices[0].delta:
                    delta_content = chunk.choices[0].delta.content
                    if delta_content:
                        yield delta_content
        except OpenAIError as e:
            logger.error("OpenAIProvider generate_stream failed (model: %s): %s", self._model, e)
            raise
