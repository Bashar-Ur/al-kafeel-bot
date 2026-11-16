"""LLM provider service — exports provider interface and factory function."""

from __future__ import annotations

from app.services.llm.base import ChatMessage, LLMProvider
from app.services.llm.gemini_provider import GeminiProvider
from app.services.llm.ollama_provider import OllamaProvider
from app.services.llm.openai_provider import OpenAIProvider


def get_llm_provider() -> LLMProvider:
    """Instantiate and return the LLM provider selected by ``LLM_PROVIDER`` env var.

    Supported values (case-insensitive):
        - ``openai``  — OpenAI-compatible REST endpoint (default)
        - ``gemini``  — Google Gemini via AI Studio OpenAI-compatible endpoint
        - ``ollama``  — Local Ollama server
    """
    from app.core.config import settings  # local import to avoid circular deps at module level

    provider = settings.llm_provider.strip().lower()
    if provider == "gemini":
        return GeminiProvider()
    if provider == "ollama":
        return OllamaProvider()
    # Default: openai / any OpenAI-compatible API
    return OpenAIProvider()


__all__ = [
    "ChatMessage",
    "LLMProvider",
    "OpenAIProvider",
    "GeminiProvider",
    "OllamaProvider",
    "get_llm_provider",
]
