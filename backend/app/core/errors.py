"""Global API exception handlers."""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.responses import UTF8JSONResponse

logger = logging.getLogger("al_kafeel.errors")


def register_exception_handlers(app: FastAPI) -> None:
    """Replace default error bodies with a stable JSON shape."""

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(
        request: Request,
        exc: StarletteHTTPException,
    ) -> UTF8JSONResponse:
        """Return the HTTP error detail without an HTML body."""
        logger.info(
            "http error method=%s path=%s status=%s",
            request.method,
            request.url.path,
            exc.status_code,
        )
        return UTF8JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail},
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request,
        exc: RequestValidationError,
    ) -> UTF8JSONResponse:
        """Return field-level validation errors."""
        logger.info(
            "validation error method=%s path=%s",
            request.method,
            request.url.path,
        )
        return UTF8JSONResponse(
            status_code=422,
            content={"detail": jsonable_encoder(exc.errors())},
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(
        request: Request,
        exc: Exception,
    ) -> UTF8JSONResponse:
        """Hide internal failures from clients and log the traceback."""
        logger.exception(
            "unhandled error method=%s path=%s",
            request.method,
            request.url.path,
        )
        return UTF8JSONResponse(
            status_code=500,
            content={"detail": "Internal server error"},
        )
