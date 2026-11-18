"""Phase 4 integration tests: Auth, Guest/Authenticated SSE Chat, Conversations, and Feedback."""

from __future__ import annotations

import json
from typing import Iterator
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.config import get_settings, settings
from app.db.session import SessionLocal
from app.main import app
from app.models import Conversation, Feedback, Message, User
from app.services.auth import login_rate_limiter, register_rate_limiter
from app.services.rag.pipeline import AnswerSources, SourceItem

client = TestClient(app)


def _clear_db() -> None:
    """Remove all rows from users, conversations, messages, and feedback."""
    db = SessionLocal()
    try:
        db.execute(text("DELETE FROM feedback"))
        db.execute(text("DELETE FROM messages"))
        db.execute(text("DELETE FROM conversations"))
        db.execute(text("DELETE FROM users"))
        db.commit()
    finally:
        db.close()


def _count_rows() -> dict[str, int]:
    """Return total row counts across all 4 tables."""
    db = SessionLocal()
    try:
        return {
            "users": int(db.scalar(text("SELECT COUNT(*) FROM users")) or 0),
            "conversations": int(db.scalar(text("SELECT COUNT(*) FROM conversations")) or 0),
            "messages": int(db.scalar(text("SELECT COUNT(*) FROM messages")) or 0),
            "feedback": int(db.scalar(text("SELECT COUNT(*) FROM feedback")) or 0),
        }
    finally:
        db.close()


def _parse_sse_stream(raw_text: str) -> list[tuple[str | None, dict]]:
    """Parse raw SSE text into a list of (event_name, json_data) tuples."""
    events: list[tuple[str | None, dict]] = []
    for block in raw_text.strip().split("\n\n"):
        if not block.strip():
            continue
        event_name: str | None = None
        data_obj: dict = {}
        for line in block.splitlines():
            if line.startswith("event:"):
                event_name = line[len("event:") :].strip()
            elif line.startswith("data:"):
                data_obj = json.loads(line[len("data:") :].strip())
        events.append((event_name, data_obj))
    return events


def _fake_answer_stream(question: str, history: list[dict], k: int | None = None) -> Iterator[str | AnswerSources]:
    """Deterministic fake RAG stream for fast API testing."""
    yield "تُحدد تفاصيل "
    yield "القبول وفق الضوابط الرسمية."
    yield AnswerSources(
        sources=[
            SourceItem(
                id="FAQ-0002",
                question="ما إجراءات شروط القبول في جامعة الكفيل؟",
                category="القبول والتسجيل",
            )
        ]
    )


@pytest.fixture(autouse=True)
def _reset_state():
    """Ensure each test starts with a clean database and fresh rate limiters."""
    _clear_db()
    login_rate_limiter.reset()
    register_rate_limiter.reset()
    yield
    _clear_db()
    login_rate_limiter.reset()
    register_rate_limiter.reset()


class TestGuestChatZeroDBRows:
    """Confirm POST /api/chat/guest streams SSE and leaves zero rows in the DB."""

    def test_guest_chat_sse_and_zero_db_rows(self) -> None:
        assert _count_rows() == {"users": 0, "conversations": 0, "messages": 0, "feedback": 0}

        with patch("app.services.chat_service.answer_stream", side_effect=_fake_answer_stream):
            response = client.post(
                "/api/chat/guest",
                json={
                    "question": "شنو شروط القبول؟",
                    "history": [
                        {"role": "user", "content": "مرحبا"},
                        {"role": "assistant", "content": "أهلاً بك!"},
                    ],
                },
            )

        assert response.status_code == 200
        assert "text/event-stream" in response.headers["content-type"]

        events = _parse_sse_stream(response.text)
        assert len(events) == 3
        assert events[0] == ("token", {"type": "token", "content": "تُحدد تفاصيل "})
        assert events[1] == ("token", {"type": "token", "content": "القبول وفق الضوابط الرسمية."})
        assert events[2][0] == "sources"
        assert events[2][1]["sources"] == [
            {
                "id": "FAQ-0002",
                "question": "ما إجراءات شروط القبول في جامعة الكفيل؟",
                "category": "القبول والتسجيل",
            }
        ]

        # Confirm zero rows exist in the database after guest chat
        assert _count_rows() == {"users": 0, "conversations": 0, "messages": 0, "feedback": 0}


class TestAuthFlowAndRateLimiting:
    """Test registration, login, refresh, /me, and login rate limiting."""

    def test_register_login_refresh_and_me(self) -> None:
        # 1. Register
        reg_res = client.post(
            "/api/auth/register",
            json={
                "full_name": "علي حسن الكفيلي",
                "email": "Ali.Hassan@alkafeel.edu.iq",
                "password": "StrongPassword123!",
            },
        )
        assert reg_res.status_code == 201
        reg_data = reg_res.json()
        assert reg_data["user"]["email"] == "ali.hassan@alkafeel.edu.iq"
        assert reg_data["user"]["full_name"] == "علي حسن الكفيلي"
        assert reg_data["access_token"]
        assert reg_data["refresh_token"]

        # Duplicate email rejected with 409
        dup_res = client.post(
            "/api/auth/register",
            json={
                "full_name": "علي حسن",
                "email": "ali.hassan@alkafeel.edu.iq",
                "password": "StrongPassword123!",
            },
        )
        assert dup_res.status_code == 409

        # 2. Login
        login_res = client.post(
            "/api/auth/login",
            json={
                "email": "ali.hassan@alkafeel.edu.iq",
                "password": "StrongPassword123!",
            },
        )
        assert login_res.status_code == 200
        tokens = login_res.json()
        access_token = tokens["access_token"]
        refresh_token = tokens["refresh_token"]

        # 3. GET /api/auth/me
        me_res = client.get(
            "/api/auth/me",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        assert me_res.status_code == 200
        assert me_res.json()["email"] == "ali.hassan@alkafeel.edu.iq"

        # 4. POST /api/auth/refresh
        ref_res = client.post(
            "/api/auth/refresh",
            json={"refresh_token": refresh_token},
        )
        assert ref_res.status_code == 200
        assert ref_res.json()["access_token"]

        # Access token cannot be used as refresh token
        bad_ref = client.post(
            "/api/auth/refresh",
            json={"refresh_token": access_token},
        )
        assert bad_ref.status_code == 401

    def test_login_rate_limiting(self) -> None:
        client.post(
            "/api/auth/register",
            json={
                "full_name": "طالب تجريبي",
                "email": "ratelimit@alkafeel.edu.iq",
                "password": "CorrectPassword123",
            },
        )

        # 5 failed login attempts return 401
        for _ in range(5):
            r = client.post(
                "/api/auth/login",
                json={"email": "ratelimit@alkafeel.edu.iq", "password": "WrongPassword"},
            )
            assert r.status_code == 401

        # 6th attempt within the window returns 429 Too Many Requests
        blocked = client.post(
            "/api/auth/login",
            json={"email": "ratelimit@alkafeel.edu.iq", "password": "CorrectPassword123"},
        )
        assert blocked.status_code == 429

    def test_registration_rate_limiting(self) -> None:
        """Repeated registrations from the same IP are rate-limited with 429."""
        for i in range(5):
            r = client.post(
                "/api/auth/register",
                json={
                    "full_name": f"طالب {i}",
                    "email": f"student{i}@alkafeel.edu.iq",
                    "password": "StrongPassword123!",
                },
            )
            assert r.status_code == 201

        blocked = client.post(
            "/api/auth/register",
            json={
                "full_name": "طالب سادس",
                "email": "student6@alkafeel.edu.iq",
                "password": "StrongPassword123!",
            },
        )
        assert blocked.status_code == 429

    def test_refuses_to_start_outside_dev_mode_with_default_jwt_secret(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """App refuses to load settings outside dev/test mode if JWT_SECRET is 'change-me'."""
        get_settings.cache_clear()
        try:
            monkeypatch.setenv("ENVIRONMENT", "production")
            monkeypatch.setenv("JWT_SECRET", "change-me")
            with pytest.raises(RuntimeError, match="JWT_SECRET"):
                get_settings()

            get_settings.cache_clear()
            monkeypatch.setenv("ENVIRONMENT", "staging")
            monkeypatch.setenv("JWT_SECRET", "change-me")
            with pytest.raises(RuntimeError, match="JWT_SECRET"):
                get_settings()
        finally:
            get_settings.cache_clear()

    def test_tokens_passwords_and_api_key_never_appear_in_logs_or_errors(
        self, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Tokens, plaintext passwords, and LLM_API_KEY must never leak in logs or error bodies."""
        secret_password = "UltraSecretStudentPassword!99"
        fake_llm_key = "sk-super-secret-llm-key-do-not-log"
        monkeypatch.setattr(settings, "llm_api_key", fake_llm_key)

        with caplog.at_level("DEBUG"):
            reg_res = client.post(
                "/api/auth/register",
                json={
                    "full_name": "طالب الأمان",
                    "email": "sec@alkafeel.edu.iq",
                    "password": secret_password,
                },
            )
            assert reg_res.status_code == 201
            access_tok = reg_res.json()["access_token"]
            refresh_tok = reg_res.json()["refresh_token"]

            # Trigger 401, 404, and 422 error responses
            err_401 = client.post(
                "/api/auth/login",
                json={"email": "sec@alkafeel.edu.iq", "password": secret_password + "-wrong"},
            )
            err_404 = client.get(
                "/api/conversations/99999",
                headers={"Authorization": f"Bearer {access_tok}"},
            )
            err_422 = client.post("/api/chat", headers={"Authorization": f"Bearer {access_tok}"}, json={})

        assert err_401.status_code == 401
        assert err_404.status_code == 404
        assert err_422.status_code == 422

        combined_output = "\n".join(
            [caplog.text, err_401.text, err_404.text, err_422.text]
        )
        assert secret_password not in combined_output
        assert access_tok not in combined_output
        assert refresh_tok not in combined_output
        assert fake_llm_key not in combined_output


class TestAuthenticatedChatConversationsAndFeedback:
    """Test authenticated SSE chat, conversation CRUD, ownership isolation, and feedback."""

    def test_full_authenticated_lifecycle(self) -> None:
        # Register User A and User B
        user_a = client.post(
            "/api/auth/register",
            json={
                "full_name": "زينب محمد",
                "email": "zainab@alkafeel.edu.iq",
                "password": "PasswordA123!",
            },
        ).json()
        headers_a = {"Authorization": f"Bearer {user_a['access_token']}"}

        user_b = client.post(
            "/api/auth/register",
            json={
                "full_name": "أحمد علي",
                "email": "ahmed@alkafeel.edu.iq",
                "password": "PasswordB123!",
            },
        ).json()
        headers_b = {"Authorization": f"Bearer {user_b['access_token']}"}

        # 1. Authenticated chat creates a conversation and auto-generates title
        with patch("app.services.chat_service.answer_stream", side_effect=_fake_answer_stream):
            chat_res = client.post(
                "/api/chat",
                headers=headers_a,
                json={"question": "شنو شروط القبول في جامعة الكفيل؟"},
            )
        assert chat_res.status_code == 200
        events = _parse_sse_stream(chat_res.text)
        final_event = events[-1][1]
        conv_id = final_event["conversation_id"]
        assistant_msg_id = final_event["assistant_message_id"]
        user_msg_id = final_event["user_message_id"]
        assert final_event["title"] == "شنو شروط القبول في جامعة الكفيل؟"
        assert len(final_event["sources"]) == 1

        # 2. List conversations for User A
        list_res = client.get("/api/conversations", headers=headers_a)
        assert list_res.status_code == 200
        convs = list_res.json()
        assert len(convs) == 1
        assert convs[0]["id"] == conv_id
        assert convs[0]["title"] == "شنو شروط القبول في جامعة الكفيل؟"

        # User B sees 0 conversations and gets 404 on User A's conversation
        assert client.get("/api/conversations", headers=headers_b).json() == []
        assert client.get(f"/api/conversations/{conv_id}", headers=headers_b).status_code == 404
        assert (
            client.patch(
                f"/api/conversations/{conv_id}",
                headers=headers_b,
                json={"title": "اختراق"},
            ).status_code
            == 404
        )
        assert client.delete(f"/api/conversations/{conv_id}", headers=headers_b).status_code == 404

        # 3. Get conversation detail with messages
        detail_res = client.get(f"/api/conversations/{conv_id}", headers=headers_a)
        assert detail_res.status_code == 200
        detail = detail_res.json()
        assert len(detail["messages"]) == 2
        assert detail["messages"][0]["role"] == "user"
        assert detail["messages"][1]["role"] == "assistant"
        assert detail["messages"][1]["sources"][0]["id"] == "FAQ-0002"

        # 4. Rename conversation
        patch_res = client.patch(
            f"/api/conversations/{conv_id}",
            headers=headers_a,
            json={"title": "استفسار القبول والتسجيل"},
        )
        assert patch_res.status_code == 200
        assert patch_res.json()["title"] == "استفسار القبول والتسجيل"

        # 5. Submit feedback (thumbs up) on assistant message
        fb_res = client.post(
            "/api/feedback",
            headers=headers_a,
            json={
                "message_id": assistant_msg_id,
                "rating": "up",
                "comment": "إجابة دقيقة وممتازة",
            },
        )
        assert fb_res.status_code == 201
        assert fb_res.json()["rating"] == "up"
        assert fb_res.json()["comment"] == "إجابة دقيقة وممتازة"

        # Reject feedback on user message (400) or from another user (404)
        assert (
            client.post(
                "/api/feedback",
                headers=headers_a,
                json={"message_id": user_msg_id, "rating": "down"},
            ).status_code
            == 400
        )
        assert (
            client.post(
                "/api/feedback",
                headers=headers_b,
                json={"message_id": assistant_msg_id, "rating": "down"},
            ).status_code
            == 404
        )

        # 6. Delete conversation
        del_res = client.delete(f"/api/conversations/{conv_id}", headers=headers_a)
        assert del_res.status_code == 200
        assert del_res.json() == {"id": conv_id, "deleted": True}
        assert client.get(f"/api/conversations/{conv_id}", headers=headers_a).status_code == 404

    def test_openapi_schema_includes_all_phase4_paths(self) -> None:
        schema = client.get("/openapi.json").json()
        paths = schema["paths"]
        for expected in (
            "/api/auth/register",
            "/api/auth/login",
            "/api/auth/refresh",
            "/api/auth/me",
            "/api/chat/guest",
            "/api/chat",
            "/api/conversations",
            "/api/conversations/{conversation_id}",
            "/api/feedback",
        ):
            assert expected in paths
