"""Authentication service layer.

Designed so switching from ``email + password`` to ``student_id + password``
requires changing only ``_IDENTIFIER_ATTR`` and ``validate_identifier``.
"""

from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import User
from app.schemas.auth import (
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    UserRead,
)
from app.services.auth.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    login_rate_limiter,
    register_rate_limiter,
    verify_password,
)

# Single point of configuration for the primary login identifier column on User.
# To switch to student_id later, add User.student_id and point _IDENTIFIER_ATTR = "student_id".
_IDENTIFIER_ATTR = "email"


def get_user_by_identifier(db: Session, identifier: str) -> User | None:
    """Look up a user by their normalized login identifier (currently email)."""
    column = getattr(User, _IDENTIFIER_ATTR)
    stmt = select(User).where(column == identifier.strip().lower())
    return db.scalar(stmt)


def get_user_by_id(db: Session, user_id: int) -> User | None:
    """Look up a user by primary key."""
    return db.get(User, user_id)


def _issue_tokens_for_user(user: User) -> TokenResponse:
    """Build a ``TokenResponse`` containing access + refresh JWTs and user profile."""
    identifier_value = getattr(user, _IDENTIFIER_ATTR)
    access_token = create_access_token(user.id, identifier_value)
    refresh_token = create_refresh_token(user.id, identifier_value)
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
        user=UserRead.model_validate(user),
    )


def register_user(
    db: Session,
    payload: RegisterRequest,
    client_ip: str = "unknown",
) -> TokenResponse:
    """Register a new student account with IP rate limiting and return initial JWT tokens."""
    rate_key = f"register:{client_ip}"
    register_rate_limiter.check(rate_key)
    register_rate_limiter.record_Attempt(rate_key)

    existing = get_user_by_identifier(db, payload.email)
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        )

    user = User(
        full_name=payload.full_name,
        email=payload.email,
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return _issue_tokens_for_user(user)


def authenticate_user(
    db: Session,
    payload: LoginRequest,
    client_ip: str = "unknown",
) -> TokenResponse:
    """Authenticate a student with rate limiting and return JWT tokens."""
    rate_key = f"{client_ip}:{payload.email}"
    login_rate_limiter.check(rate_key)
    login_rate_limiter. check(client_ip)

    user = get_user_by_identifier(db, payload.email)
    if user is None or not verify_password(payload.password, user.password_hash):
        login_rate_limiter.record_Attempt(rate_key)
        login_rate_limiter.record_Attempt(client_ip)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    login_rate_limiter.clear_key(rate_key)
    return _issue_tokens_for_user(user)


def refresh_user_tokens(db: Session, refresh_token: str) -> TokenResponse:
    """Validate a refresh token and issue a fresh token pair."""
    claims = decode_token(refresh_token, expected_type="refresh")
    try:
        user_id = int(claims["sub"])
    except (ValueError, TypeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token subject",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    user = get_user_by_id(db, user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account no longer exists",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return _issue_tokens_for_user(user)
