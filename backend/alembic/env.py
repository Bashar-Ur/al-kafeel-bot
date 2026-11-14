"""Alembic migration environment.

The database URL always comes from application settings, so SQLite, PostgreSQL,
and MySQL share one migration history.
"""

from __future__ import annotations

from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import Connection

from app.core.config import resolve_database_url, settings
from app.db.base import Base
from app.db.session import _enable_sqlite_foreign_keys  # noqa: F401  (registers the listener)
from app.models import Conversation, Feedback, Message, User  # noqa: F401

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata
database_url = resolve_database_url(settings.database_url)


def _configure_context(connection: Connection | None = None, url: str | None = None) -> None:
    """Apply shared Alembic options, including SQLite batch mode."""
    kwargs: dict = {
        "target_metadata": target_metadata,
        "compare_type": True,
        "render_as_batch": database_url.startswith("sqlite"),
    }
    if connection is not None:
        kwargs["connection"] = connection
    if url is not None:
        kwargs["url"] = url
        kwargs["literal_binds"] = True
        kwargs["dialect_opts"] = {"paramstyle": "named"}
    context.configure(**kwargs)


def run_migrations_offline() -> None:
    """Run migrations without opening a DB-API connection."""
    _configure_context(url=database_url)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations against the configured database."""
    connectable = context.config.attributes.get("connection")
    if connectable is None:
        from sqlalchemy import create_engine

        connectable = create_engine(database_url, poolclass=pool.NullPool)

    if isinstance(connectable, Connection):
        _configure_context(connection=connectable)
        with context.begin_transaction():
            context.run_migrations()
        return

    with connectable.connect() as connection:
        _configure_context(connection=connection)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
