"""FastAPI application factory for Al-Kafeel Bot."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api.router import api_router
from app.core.config import settings
from app.core.errors import register_exception_handlers
from app.core.logging import setup_logging
from app.core.responses import UTF8JSONResponse

logger = logging.getLogger("al_kafeel")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Log process start/stop and warm up the RAG index and embedding model."""
    logger.info("starting %s version=%s", settings.app_name, __version__)
    if settings.environment.lower() != "test":
        try:
            from app.services.rag import warm_up

            warm_up()
            logger.info("RAG index and embedding model warmed up at startup")
        except Exception as exc:  # noqa: BLE001
            logger.warning("RAG startup warm-up skipped: %s", exc)
    yield
    logger.info("stopping %s", settings.app_name)


def create_app() -> FastAPI:
    """Build the FastAPI app with CORS, JSON errors, and the health route."""
    setup_logging()
    app = FastAPI(
        title=settings.app_name,
        description="نظام روبوت محادثة لشؤون الطلاب — AI-powered student affairs chatbot.",
        version=__version__,
        default_response_class=UTF8JSONResponse,
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list(),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def log_requests(request, call_next):
        """Log method, path, and status for every request."""
        response = await call_next(request)
        logger.info(
            "%s %s -> %s",
            request.method,
            request.url.path,
            response.status_code,
        )
        return response

    register_exception_handlers(app)
    app.include_router(api_router, prefix=settings.api_prefix)
    return app


app = create_app()
