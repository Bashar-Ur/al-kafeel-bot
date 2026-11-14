"""Health-check response schema."""

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Liveness payload. ``service_ar`` doubles as a UTF-8 round-trip check."""

    status: str = Field(examples=["ok"])
    service: str
    service_ar: str
