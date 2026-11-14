"""Liveness endpoint."""

from fastapi import APIRouter

from app.core.config import settings
from app.schemas.health import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Report that the API process is running.

    The Arabic service name is returned as raw UTF-8 so clients can confirm
    the response encoding without a database round trip.
    """
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        service_ar="بوت الكفيل",
    )
