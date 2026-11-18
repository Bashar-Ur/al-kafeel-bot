"""Password hashing (bcrypt), JWT token issuing/verification, and login rate limiting."""

from __future__ import annotations

import hashlib
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from threading import Lock
from typing import Any, Literal

import bcrypt
import jwt
from fastapi import HTTPException, status

from app.core.config import settings


def _signing_key() -> bytes:
    """Return a >=32-byte key derived from ``settings.jwt_secret`` for HS256."""
    raw = settings.jwt_secret.encode("utf-8")
    if len(raw) >= 32:
        return raw
    return hashlib.sha256(raw).digest()


def hash_password(password: str) -> str:
    """Hash a plaintext password using bcrypt."""
    pw_bytes = password.encode("utf-8")[:72]
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(pw_bytes, salt).decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored bcrypt hash."""
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8")[:72],
            password_hash.encode("utf-8"),
        )
    except (ValueError, TypeError):
        return False


def _create_jwt_token(
    subject: str | int,
    token_type: Literal["access", "refresh"],
    expires_delta: timedelta,
    extra_claims: dict[str, Any] | None = None,
) -> str:
    """Create a signed JWT with ``sub``, ``type``, ``iat``, and ``exp`` claims."""
    now = datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "sub": str(subject),
        "type": token_type,
        "iat": int(now.timestamp()),
        "exp": int((now + expires_delta).timestamp()),
    }
    if extra_claims:
        payload.update(extra_claims)
    return jwt.encode(payload, _signing_key(), algorithm=settings.jwt_algorithm)


def create_access_token(user_id: int, identifier: str) -> str:
    """Create a short-lived JWT access token."""
    return _create_jwt_token(
        subject=user_id,
        token_type="access",
        expires_delta=timedelta(minutes=settings.access_token_expire_minutes),
        extra_claims={"identifier": identifier},
    )


def create_refresh_token(user_id: int, identifier: str) -> str:
    """Create a longer-lived JWT refresh token."""
    return _create_jwt_token(
        subject=user_id,
        token_type="refresh",
        expires_delta=timedelta(days=settings.refresh_token_expire_days),
        extra_claims={"identifier": identifier},
    )


def decode_token(token: str, expected_type: Literal["access", "refresh"]) -> dict[str, Any]:
    """Decode and validate a JWT, enforcing expiration and token ``type``."""
    try:
        payload = jwt.decode(
            token,
            _signing_key(),
            algorithms=[settings.jwt_algorithm],
        )
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    if payload.get("type") != expected_type:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Expected {expected_type} token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not payload.get("sub"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token missing subject claim",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return payload


class LoginRateLimiter:
    """Sliding-window rate limiter for ``POST /api/auth/login``."""

    def __init__(self, max_attempts: int = 5, window_seconds: float = 60.0) -> None:
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self._attempts: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def check(self, key: str) -> None:
        """Raise 429 Too Many Requests if ``key`` exceeded ``max_attempts`` in the window."""
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            q = self._attempts[key]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= self.max_attempts:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many login attempts. Please wait a minute and try again.",
                )

    def record_Attempt(self, key: str) -> None:
        """Record a login attempt timestamp for ``key``."""
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            q = self._attempts[key]
            while q and q[0] < cutoff:
                q.popleft()
            q.append(now)

    def clear_key(self, key: str) -> None:
        """Clear recorded attempts for ``key`` after a successful login."""
        with self._lock:
            self._attempts.pop(key, None)

    def reset(self) -> None:
        """Clear all rate-limit state (useful in tests)."""
        with self._lock:
            self._attempts.clear()


login_rate_limiter = LoginRateLimiter(max_attempts=5, window_seconds=60.0)
register_rate_limiter = LoginRateLimiter(max_attempts=5, window_seconds=60.0)
