"""Arabic persistence, JSON citations, check constraints, and cascade deletes."""

from __future__ import annotations

import sqlite3

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.db.session import SessionLocal
from app.models import Conversation, Feedback, Message, User
from tests.conftest import TEST_DB_PATH

ARABIC_QUESTION = "ما هي شروط التسجيل في الفصل الدراسي؟"
ARABIC_ANSWER = "يتم التسجيل عبر بوابة شؤون الطلاب وفق التقويم الجامعي."
ARABIC_COMMENT = "الإجابة واضحة، شكراً"


def test_arabic_roundtrip_json_sources_and_cascade() -> None:
    """Store Arabic text and citations, then delete the user and all children."""
    db = SessionLocal()
    try:
        user = User(
            full_name="باسم الطالب",
            email="basim@example.com",
            password_hash="not-a-real-hash",
        )
        db.add(user)
        db.flush()

        conversation = Conversation(user_id=user.id, title="استفسار عن التسجيل")
        db.add(conversation)
        db.flush()

        question = Message(
            conversation_id=conversation.id,
            role="user",
            content=ARABIC_QUESTION,
        )
        db.add(question)
        db.flush()

        answer = Message(
            conversation_id=conversation.id,
            role="assistant",
            content=ARABIC_ANSWER,
            sources=[{"id": 12, "question": "شروط التسجيل", "score": 0.91}],
        )
        db.add(answer)
        db.flush()

        db.add(
            Feedback(
                message_id=answer.id,
                rating="up",
                comment=ARABIC_COMMENT,
            )
        )
        db.commit()
        answer_id = answer.id
        user_id = user.id
        conversation_id = conversation.id
    finally:
        db.close()

    raw = sqlite3.connect(TEST_DB_PATH)
    try:
        content, sources, comment = raw.execute(
            """
            SELECT m.content, m.sources, f.comment
            FROM messages AS m
            JOIN feedback AS f ON f.message_id = m.id
            WHERE m.id = ?
            """,
            (answer_id,),
        ).fetchone()
    finally:
        raw.close()

    assert content == ARABIC_ANSWER
    assert "شروط التسجيل" in sources
    assert "\\u" not in sources
    assert comment == ARABIC_COMMENT

    db = SessionLocal()
    try:
        assert db.execute(text("PRAGMA foreign_keys")).scalar() == 1
        assert str(db.execute(text("PRAGMA encoding")).scalar()).lower() == "utf-8"

        loaded = db.get(Message, answer_id)
        assert loaded is not None
        assert loaded.content == ARABIC_ANSWER
        assert loaded.sources == [{"id": 12, "question": "شروط التسجيل", "score": 0.91}]

        db.delete(db.get(User, user_id))
        db.commit()

        assert db.get(User, user_id) is None
        assert db.get(Conversation, conversation_id) is None
        assert db.scalar(text("SELECT COUNT(*) FROM messages")) == 0
        assert db.scalar(text("SELECT COUNT(*) FROM feedback")) == 0
    finally:
        db.close()


def test_role_and_rating_checks() -> None:
    """The database rejects roles and ratings outside the allowed sets."""
    db = SessionLocal()
    try:
        user = User(
            full_name="Test Student",
            email="checks@example.com",
            password_hash="hash",
        )
        conversation = Conversation(user=user, title="Checks")
        db.add(conversation)
        db.flush()
        db.add(
            Message(
                conversation_id=conversation.id,
                role="system",
                content="not allowed",
            )
        )
        with pytest.raises(IntegrityError):
            db.commit()
    finally:
        db.rollback()
        db.close()

    db = SessionLocal()
    try:
        user = User(
            full_name="Test Student",
            email="checks@example.com",
            password_hash="hash",
        )
        conversation = Conversation(user=user, title="Checks")
        db.add(conversation)
        db.flush()
        message = Message(
            conversation_id=conversation.id,
            role="assistant",
            content="مسموح",
        )
        db.add(message)
        db.flush()
        db.add(Feedback(message_id=message.id, rating="maybe", comment=None))
        with pytest.raises(IntegrityError):
            db.commit()
    finally:
        db.rollback()
        db.close()
