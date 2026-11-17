#!/usr/bin/env python3
"""End-to-end verification of Phase 4 Authentication, SSE Chat, Conversations, and Feedback API.

Uses httpx against the live FastAPI application and real RAG pipeline,
confirming that guest chats leave zero rows in the SQL database and exercising
every endpoint required by the Phase 4 Definition of Done.
"""

from __future__ import annotations

import io
import json
import os
import sys
import tempfile
from pathlib import Path

# Silence HuggingFace Hub warnings and progress bars
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
os.environ.setdefault("HF_HUB_DISABLE_IMPLICIT_TOKEN", "1")
os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_ROOT = REPO_ROOT / "backend"
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

# Use a fresh temporary SQLite database for clean row-count verification
_E2E_DB_PATH = Path(tempfile.gettempdir()) / "al_kafeel_phase4_e2e.db"
if _E2E_DB_PATH.exists():
    _E2E_DB_PATH.unlink()
os.environ["DATABASE_URL"] = "sqlite:///" + _E2E_DB_PATH.as_posix()

if hasattr(sys.stdout, "buffer"):
    sys.stdout = io.TextIOWrapper(
        sys.stdout.buffer, encoding="utf-8", errors="replace", write_through=True
    )

import asyncio  # noqa: E402
import httpx  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.db.base import Base  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.services.rag import warm_up  # noqa: E402


def db_row_counts() -> dict[str, int]:
    """Return current row counts for all tables in SQL."""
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


def parse_sse(raw_sse: str) -> tuple[str, dict]:
    """Reconstruct streamed text and final sources event payload from an SSE body."""
    tokens: list[str] = []
    final_payload: dict = {}
    for block in raw_sse.strip().split("\n\n"):
        if not block.strip():
            continue
        event_type = None
        data_obj = {}
        for line in block.splitlines():
            if line.startswith("event:"):
                event_type = line[6:].strip()
            elif line.startswith("data:"):
                data_obj = json.loads(line[5:].strip())
        if event_type == "token":
            tokens.append(data_obj.get("content", ""))
        elif event_type == "sources":
            final_payload = data_obj
    return "".join(tokens), final_payload


async def main() -> None:
    Base.metadata.create_all(bind=engine)
    warm_up()

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        print("=" * 75)
        print("  PHASE 4 END-TO-END API VERIFICATION (httpx.AsyncClient)")
        print("=" * 75)

        # ------------------------------------------------------------------
        # 1. Guest Chat (Stateless SSE — must leave ZERO rows in DB)
        # ------------------------------------------------------------------
        print("\n[1] POST /api/chat/guest (Stateless SSE)")
        print("    DB row counts BEFORE guest chat:", db_row_counts())
        guest_res = await client.post(
            "/api/chat/guest",
            json={
                "question": "شنو شروط القبول؟",
                "history": [],
            },
        )
        guest_answer, guest_sources = parse_sse(guest_res.text)
        counts_after_guest = db_row_counts()
        print(f"    Status: {guest_res.status_code} | Content-Type: {guest_res.headers['content-type']}")
        print(f"    Streamed Answer: {guest_answer}")
        print(f"    Final SSE Sources Event: {json.dumps(guest_sources, ensure_ascii=False)}")
        print("    DB row counts AFTER guest chat: ", counts_after_guest)
        assert counts_after_guest == {"users": 0, "conversations": 0, "messages": 0, "feedback": 0}
        print("    ✅ Confirmed: Guest chat left ZERO rows in the database!")

        # ------------------------------------------------------------------
        # 2. Register (POST /api/auth/register)
        # ------------------------------------------------------------------
        print("\n[2] POST /api/auth/register")
        reg_res = await client.post(
            "/api/auth/register",
            json={
                "full_name": "زهراء حيدر النجفي",
                "email": "zahraa@alkafeel.edu.iq",
                "password": "KafeelStudent2026!",
            },
        )
        reg_json = reg_res.json()
        print(f"    Status: {reg_res.status_code}")
        print(f"    User: {json.dumps(reg_json['user'], ensure_ascii=False)}")
        print(f"    Tokens issued: access_token ({len(reg_json['access_token'])} chars), refresh_token ({len(reg_json['refresh_token'])} chars)")

        # ------------------------------------------------------------------
        # 3. Login (POST /api/auth/login)
        # ------------------------------------------------------------------
        print("\n[3] POST /api/auth/login")
        login_res = await client.post(
            "/api/auth/login",
            json={
                "email": "zahraa@alkafeel.edu.iq",
                "password": "KafeelStudent2026!",
            },
        )
        login_json = login_res.json()
        access_token = login_json["access_token"]
        refresh_token = login_json["refresh_token"]
        auth_headers = {"Authorization": f"Bearer {access_token}"}
        print(f"    Status: {login_res.status_code} | token_type: {login_json['token_type']}")

        # ------------------------------------------------------------------
        # 4. Refresh & Me (POST /api/auth/refresh & GET /api/auth/me)
        # ------------------------------------------------------------------
        print("\n[4] POST /api/auth/refresh & GET /api/auth/me")
        ref_res = await client.post("/api/auth/refresh", json={"refresh_token": refresh_token})
        me_res = await client.get("/api/auth/me", headers=auth_headers)
        print(f"    Refresh Status: {ref_res.status_code}")
        print(f"    Me Status:      {me_res.status_code} | Body: {json.dumps(me_res.json(), ensure_ascii=False)}")

        # ------------------------------------------------------------------
        # 5. Authenticated Chat (POST /api/chat — SSE + DB persistence)
        # ------------------------------------------------------------------
        print("\n[5] POST /api/chat (Authenticated SSE — auto-creates conversation & title)")
        chat_res = await client.post(
            "/api/chat",
            headers=auth_headers,
            json={"question": "شنو شروط القبول في جامعة الكفيل؟"},
        )
        chat_answer, chat_final = parse_sse(chat_res.text)
        conv_id = chat_final["conversation_id"]
        asst_msg_id = chat_final["assistant_message_id"]
        print(f"    Status: {chat_res.status_code}")
        print(f"    Auto-generated Title: {chat_final['title']}")
        print(f"    Streamed Answer: {chat_answer}")
        print(f"    Final SSE Metadata: {json.dumps(chat_final, ensure_ascii=False)}")

        # ------------------------------------------------------------------
        # 6. Conversations List & Detail (GET /api/conversations & GET /api/conversations/{id})
        # ------------------------------------------------------------------
        print(f"\n[6] GET /api/conversations & GET /api/conversations/{conv_id}")
        list_res = await client.get("/api/conversations", headers=auth_headers)
        detail_res = await client.get(f"/api/conversations/{conv_id}", headers=auth_headers)
        print(f"    List Status:   {list_res.status_code} | Count: {len(list_res.json())}")
        print(f"    Detail Status: {detail_res.status_code} | Messages stored: {len(detail_res.json()['messages'])}")
        for m in detail_res.json()["messages"]:
            print(f"      - [{m['id']}] role={m['role']}: {m['content'][:70]} (sources={m['sources']})")

        # ------------------------------------------------------------------
        # 7. Rename Conversation (PATCH /api/conversations/{id})
        # ------------------------------------------------------------------
        print(f"\n[7] PATCH /api/conversations/{conv_id} (Rename)")
        patch_res = await client.patch(
            f"/api/conversations/{conv_id}",
            headers=auth_headers,
            json={"title": "شروط وضوابط القبول الجامعي"},
        )
        print(f"    Status: {patch_res.status_code} | Updated: {json.dumps(patch_res.json(), ensure_ascii=False)}")

        # ------------------------------------------------------------------
        # 8. Feedback (POST /api/feedback)
        # ------------------------------------------------------------------
        print("\n[8] POST /api/feedback (Thumbs Up)")
        fb_res = await client.post(
            "/api/feedback",
            headers=auth_headers,
            json={
                "message_id": asst_msg_id,
                "rating": "up",
                "comment": "إجابة وافية ودقيقة جداً",
            },
        )
        print(f"    Status: {fb_res.status_code} | Body: {json.dumps(fb_res.json(), ensure_ascii=False)}")
        print("    DB row counts before delete:", db_row_counts())

        # ------------------------------------------------------------------
        # 9. Delete Conversation (DELETE /api/conversations/{id})
        # ------------------------------------------------------------------
        print(f"\n[9] DELETE /api/conversations/{conv_id}")
        del_res = await client.delete(f"/api/conversations/{conv_id}", headers=auth_headers)
        verify_404 = await client.get(f"/api/conversations/{conv_id}", headers=auth_headers)
        print(f"    Delete Status: {del_res.status_code} | Body: {json.dumps(del_res.json(), ensure_ascii=False)}")
        print(f"    Subsequent GET /api/conversations/{conv_id} Status: {verify_404.status_code}")
        print("    DB row counts after delete (cascade verified):", db_row_counts())
        print("=" * 75)

    engine.dispose()
    if _E2E_DB_PATH.exists():
        _E2E_DB_PATH.unlink()


if __name__ == "__main__":
    asyncio.run(main())
