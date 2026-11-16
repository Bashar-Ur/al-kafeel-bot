"""Google Gemini LLM Provider implementation."""

from __future__ import annotations

import logging
from typing import Any, Iterator

from app.core.config import settings
from app.services.llm.base import ChatMessage, LLMProvider
from app.services.llm.openai_provider import OpenAIProvider

logger = logging.getLogger(__name__)


class GeminiProvider(LLMProvider):
    """Google Gemini provider via the official Google AI Studio OpenAI endpoint."""

    DEFAULT_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
    DEFAULT_MODEL = "models/gemini-flash-lite-latest"

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        timeout: float = 30.0,
    ) -> None:
        chosen_api_key = api_key or settings.llm_api_key
        chosen_base_url = base_url or settings.llm_base_url or self.DEFAULT_BASE_URL
        chosen_model = model or settings.llm_model or self.DEFAULT_MODEL

        self._inner = OpenAIProvider(
            api_key=chosen_api_key,
            base_url=chosen_base_url,
            model=chosen_model,
            timeout=timeout,
        )

    @property
    def provider_name(self) -> str:
        return "gemini"

    @property
    def model_name(self) -> str:
        return self._inner.model_name

    def generate(
        self,
        messages: list[ChatMessage],
        temperature: float = 0.2,
        max_tokens: int | None = None,
        **kwargs: Any,
    ) -> str:
        return self._inner.generate(
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            **kwargs,
        )

    def generate_stream(
        self,
        messages: list[ChatMessage],
        temperature: float = 0.2,
        max_tokens: int | None = None,
        **kwargs: Any,
    ) -> Iterator[str]:
        return self._inner.generate_stream(
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            **kwargs,
        )
