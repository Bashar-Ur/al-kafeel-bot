"""Abstract LLM Provider interface and message schemas."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Iterator, Literal


@dataclass(frozen=True)
class ChatMessage:
    """Represents a message in a chat completion conversation."""

    role: Literal["system", "user", "assistant"]
    content: str

    def to_dict(self) -> dict[str, str]:
        """Convert to standard OpenAI-style message dictionary."""
        return {"role": self.role, "content": self.content}


class LLMProvider(ABC):
    """Abstract base class for all LLM providers in Al-Kafeel Bot."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Name of the provider (e.g., 'openai', 'ollama', 'gemini')."""
        ...

    @property
    @abstractmethod
    def model_name(self) -> str:
        """Model identifier used by the provider."""
        ...

    @abstractmethod
    def generate(
        self,
        messages: list[ChatMessage],
        temperature: float = 0.2,
        max_tokens: int | None = None,
        **kwargs: Any,
    ) -> str:
        """Generate a complete text response synchronously.

        Args:
            messages: List of conversation messages.
            temperature: Sampling temperature (lower = more deterministic/grounded).
            max_tokens: Maximum tokens to generate.

        Returns:
            Generated response string.
        """
        ...

    @abstractmethod
    def generate_stream(
        self,
        messages: list[ChatMessage],
        temperature: float = 0.2,
        max_tokens: int | None = None,
        **kwargs: Any,
    ) -> Iterator[str]:
        """Generate a streaming text response yielding token chunks.

        Args:
            messages: List of conversation messages.
            temperature: Sampling temperature.
            max_tokens: Maximum tokens to generate.

        Yields:
            Token text chunks as they arrive.
        """
        ...
