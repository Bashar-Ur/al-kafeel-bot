"""Authentication endpoints: register, login, refresh, and me."""

from __future__ import annotations

from fastapi import APIRouter, Request, status

from app.api.deps import CurrentUserDep, DBSessionDep
from app.schemas.auth import (
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserRead,
)
from app.services.auth import (
    authenticate_user,
    refresh_user_tokens,
    register_user,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new student account",
)
def register(payload: RegisterRequest, request: Request, db: DBSessionDep) -> TokenResponse:
    """Create a new student account with a bcrypt-hashed password and return JWT tokens."""
    client_ip = request.client.host if request.client else "unknown"
    return register_user(db, payload, client_ip=client_ip)


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Sign in and receive access + refresh JWTs",
)
def login(payload: LoginRequest, request: Request, db: DBSessionDep) -> TokenResponse:
    """Authenticate by email (or student identifier) + password with rate limiting."""
    client_ip = request.client.host if request.client else "unknown"
    return authenticate_user(db, payload, client_ip=client_ip)


@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="Exchange a refresh token for a new token pair",
)
def refresh(payload: RefreshRequest, db: DBSessionDep) -> TokenResponse:
    """Validate a refresh JWT and issue a fresh access + refresh token pair."""
    return refresh_user_tokens(db, payload.refresh_token)


@router.get(
    "/me",
    response_model=UserRead,
    summary="Get the currently authenticated student's profile",
)
def get_me(current_user: CurrentUserDep) -> UserRead:
    """Return the authenticated student's profile."""
    return UserRead.model_validate(current_user)
