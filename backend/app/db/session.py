"""Engine, session factory, and SQLite connection setup."""

from __future__ import annotations

import json
from collections.abc import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import resolve_database_url, settings


def _dumps(value: object) -> str:
    """Serialize JSON columns with literal Unicode (Arabic stays readable)."""
    return json.dumps(value, ensure_ascii=False)


def _is_sqlite(url: str) -> bool:
    """Return True when the URL targets SQLite."""
    return url.startswith("sqlite")


database_url = resolve_database_url(settings.database_url)

engine = create_engine(
    database_url,
    pool_pre_ping=not _is_sqlite(database_url),
    connect_args={"check_same_thread": False} if _is_sqlite(database_url) else {},
    json_serializer=_dumps,
    json_deserializer=json.loads,
)


@event.listens_for(Engine, "connect")
def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
    """Turn on SQLite foreign keys so ``ON DELETE CASCADE`` is enforced.

    SQLite stores TEXT as UTF-8 by default; no extra encoding pragma is required.
    """
    module = getattr(dbapi_connection.__class__, "__module__", "")
    if not module.startswith("sqlite3"):
        return
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, class_=Session)


def get_db() -> Generator[Session, None, None]:
    """Yield a database session and close it when the request finishes."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
