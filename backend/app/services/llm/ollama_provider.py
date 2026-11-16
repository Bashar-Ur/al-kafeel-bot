"""Ollama LLM Provider implementation for local/offline inference."""

from __future__ import annotations

import logging
from typing import Any, Iterator

from openai import OpenAI, OpenAIError

from app.core.config import settings
from app.services.llm.base import ChatMessage, LLMProvider

logger = logging.getLogger(__name__)


class OllamaProvider(LLMProvider):
    """Local LLM Provider running via Ollama's OpenAI-compatible API."""

    def __init__(
        self,
        base_url: str | None = None,
        model: str | None = None,
        timeout: float = 60.0,
    ) -> None:
        raw_url = base_url or settings.llm_base_url or "http://localhost:11434/v1"
        if not raw_url.endswith("/v1") and not raw_url.endswith("/v1/"):
            raw_url = raw_url.rstrip("/") + "/v1"
        self._base_url = raw_url.rstrip("/") + "/"
        self._model = model or settings.llm_model or "llama3"
        self._timeout = timeout

        self._client = OpenAI(
            api_key="ollama",  # Ollama does not require an API key
            base_url=self._base_url,
            timeout=self._timeout,
        )

    @property
    def provider_name(self) -> str:
        return "ollama"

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
        """Generate a complete text response via Ollama."""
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
            logger.error("OllamaProvider generate failed (model: %s): %s", self._model, e)
            raise

    def generate_stream(
        self,
        messages: list[ChatMessage],
        temperature: float = 0.2,
        max_tokens: int | None = None,
        **kwargs: Any,
    ) -> Iterator[str]:
        """Generate a streaming text response via Ollama."""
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
            logger.error("OllamaProvider generate_stream failed (model: %s): %s", self._model, e)
            raise
