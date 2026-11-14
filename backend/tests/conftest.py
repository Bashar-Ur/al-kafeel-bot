"""Pytest setup.

``DATABASE_URL`` is pointed at a throwaway SQLite file before the app is imported
so tests never open the development database.
"""

from __future__ import annotations

import os
from pathlib import Path

TEST_DB_PATH = Path(__file__).resolve().parent / "_test_al_kafeel.db"
if TEST_DB_PATH.exists():
    TEST_DB_PATH.unlink()

os.environ["DATABASE_URL"] = "sqlite:///" + TEST_DB_PATH.as_posix()
os.environ["JWT_SECRET"] = "test-secret"
os.environ["ENVIRONMENT"] = "test"
os.environ["CORS_ORIGINS"] = "http://localhost:5173"

import pytest
from app.db.base import Base
from app.db.session import engine


@pytest.fixture(scope="session", autouse=True)
def _create_schema():
    """Create tables from the ORM metadata for the test database."""
    Base.metadata.create_all(bind=engine)
    yield
    engine.dispose()
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()
