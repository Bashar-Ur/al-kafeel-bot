"""Pydantic v2 schemas for guest and authenticated chat endpoints."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator


class HistoryTurn(BaseModel):
    """A single prior message turn sent by a guest client."""

    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=4000)


class SourceSchema(BaseModel):
    """FAQ citation attached to an assistant answer."""

    id: str
    question: str
    category: str


class GuestChatRequest(BaseModel):
    """Payload for stateless ``POST /api/chat/guest``."""

    question: str = Field(..., max_length=2000, description="Student question in Arabic or English")
    history: list[HistoryTurn] = Field(
        default_factory=list,
        max_length=20,
        description="Recent conversation turns maintained client-side",
    )

    @field_validator("question")
    @classmethod
    def reject_empty_question(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("Question must not be empty")
        return value


class AuthenticatedChatRequest(BaseModel):
    """Payload for persistent ``POST /api/chat``."""

    question: str = Field(..., max_length=2000, description="Student question in Arabic or English")
    conversation_id: int | None = Field(
        default=None,
        ge=1,
        description="Existing conversation ID, or omit/null to create a new conversation",
    )
    regenerate: bool = Field(
        default=False,
        description=(
            "Regenerate the last answer: the trailing assistant message is deleted and the "
            "last stored user message is reused (no duplicate user message is stored)."
        ),
    )

    @field_validator("question")
    @classmethod
    def reject_empty_question(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("Question must not be empty")
        return value

    @model_validator(mode="after")
    def regenerate_requires_conversation(self) -> "AuthenticatedChatRequest":
        if self.regenerate and self.conversation_id is None:
            raise ValueError("regenerate requires conversation_id")
        return self
