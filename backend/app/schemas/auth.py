"""Pydantic v2 schemas for authentication and user identity.

Structured so switching the login identifier from ``email`` to ``student_id``
requires minimal schema changes (``identifier`` / ``student_id`` are already
accepted via ``AliasChoices`` on login).
"""

from __future__ import annotations

import re
from datetime import datetime

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def validate_identifier(value: str) -> str:
    """Validate and normalize user login identifier (currently email).

    To switch to student ID authentication later, update the regex check here
    (e.g., to match university student ID format) while keeping the rest of
    the auth pipeline unchanged.
    """
    cleaned = value.strip().lower()
    if not _EMAIL_RE.match(cleaned):
        raise ValueError("Invalid email address format")
    return cleaned


class RegisterRequest(BaseModel):
    """Payload for ``POST /api/auth/register``."""

    full_name: str = Field(..., min_length=2, max_length=200, description="Student full name")
    email: str = Field(
        ...,
        min_length=5,
        max_length=320,
        validation_alias=AliasChoices("email", "identifier", "student_id"),
        description="Student email address (or primary login identifier)",
    )
    password: str = Field(..., min_length=8, max_length=128, description="Account password")

    @field_validator("full_name")
    @classmethod
    def clean_full_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("full_name must be at least 2 characters")
        return cleaned

    @field_validator("email")
    @classmethod
    def clean_email(cls, value: str) -> str:
        return validate_identifier(value)


class LoginRequest(BaseModel):
    """Payload for ``POST /api/auth/login``."""

    email: str = Field(
        ...,
        min_length=3,
        max_length=320,
        validation_alias=AliasChoices("email", "identifier", "student_id"),
        description="Student email address (or primary login identifier)",
    )
    password: str = Field(..., min_length=1, max_length=128, description="Account password")

    @field_validator("email")
    @classmethod
    def clean_login_identifier(cls, value: str) -> str:
        return validate_identifier(value)


class RefreshRequest(BaseModel):
    """Payload for ``POST /api/auth/refresh``."""

    refresh_token: str = Field(..., min_length=10, description="JWT refresh token")


class UserRead(BaseModel):
    """Public student profile returned by auth endpoints."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: str
    created_at: datetime


class TokenResponse(BaseModel):
    """JWT access and refresh token pair with user profile."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserRead
