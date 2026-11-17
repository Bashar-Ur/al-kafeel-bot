"""Pydantic v2 schemas for conversation management and history."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class MessageRead(BaseModel):
    """A stored message inside a conversation."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    conversation_id: int
    role: Literal["user", "assistant"]
    content: str
    sources: list[dict[str, Any]] | None = None
    created_at: datetime


class ConversationSummary(BaseModel):
    """Summary item returned by ``GET /api/conversations``."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    title: str
    created_at: datetime
    updated_at: datetime


class ConversationDetail(ConversationSummary):
    """Full conversation with ordered messages returned by ``GET /api/conversations/{id}``."""

    messages: list[MessageRead] = Field(default_factory=list)


class ConversationRenameRequest(BaseModel):
    """Payload for ``PATCH /api/conversations/{id}``."""

    title: str = Field(..., min_length=1, max_length=255, description="New conversation title")

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Title cannot be blank")
        return cleaned


class ConversationDeleteResponse(BaseModel):
    """Confirmation returned by ``DELETE /api/conversations/{id}``."""

    id: int
    deleted: bool = True
