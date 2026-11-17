"""Pydantic v2 schemas for message feedback (thumbs up/down)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class FeedbackCreateRequest(BaseModel):
    """Payload for ``POST /api/feedback``."""

    message_id: int = Field(..., ge=1, description="Target assistant message ID")
    rating: Literal["up", "down"] = Field(..., description="Thumbs up ('up') or thumbs down ('down')")
    comment: str | None = Field(
        default=None,
        max_length=1000,
        description="Optional student comment explaining the rating",
    )

    @field_validator("comment")
    @classmethod
    def clean_comment(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class FeedbackRead(BaseModel):
    """Stored feedback entry returned by ``POST /api/feedback``."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    message_id: int
    rating: Literal["up", "down"]
    comment: str | None = None
    created_at: datetime
