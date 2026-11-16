"""Batch test script for the RAG pipeline — runs 11 canned questions and prints outputs.

Usage (from repo root):
    backend\\.venv\\Scripts\\python.exe scripts/pipeline_test.py
"""

from __future__ import annotations

import sys
import io
from pathlib import Path

# ---------------------------------------------------------------------------
# Path setup
# ---------------------------------------------------------------------------
_REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_REPO_ROOT / "backend"))

# Force UTF-8 output on Windows
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from app.services.rag.pipeline import AnswerSources, answer_stream  # noqa: E402

# ---------------------------------------------------------------------------
# Test questions
# ---------------------------------------------------------------------------
QUESTIONS: list[tuple[str, str, list[dict]]] = [
    # (label, question, history)
    ("1 · تحية عربية",           "السلام عليكم",                       []),
    ("2 · أجور الدراسة (عربي فصيح)", "ما هي الأجور الدراسية لكلية الطب؟", []),
    ("3 · لهجة عراقية — شلون",   "شلون اقدر اراجع نتائج امتحاناتي؟",   []),
    ("4 · لهجة عراقية — شكد",   "شكد تكلف الهوية الجامعية؟",           []),
    ("5 · سؤال متابعة (follow-up)", "وشنو الاوراق المطلوبة لذلك؟",
         [
             {"role": "user",      "content": "كيف أسجل في الجامعة؟"},
             {"role": "assistant", "content": "يمكنك التسجيل عبر الموقع الرسمي لجامعة الكفيل."},
         ]),
    ("6 · موضوع آخر — التخرج",   "ما هي متطلبات التخرج؟",              []),
    ("7 · مواعيد الدوام",        "ما هو موعد بدء الدوام الجامعي للعام الدراسي؟", []),
    ("8 · خارج النطاق (وصفة طعام)", "اطبخ لي وصفة مقلوبة",            []),
    ("9 · سؤال غير موجود (not in KB)", "ما هي شروط المنح الدراسية الخارجية التي لا تتعلق بالجامعة؟", []),
    ("10 · رسالة طويلة جداً",    "كلمة " * 310,                         []),
    ("11 · إنجليزي",             "How do I register for the new semester?", []),
]

DIVIDER = "=" * 65


def run_tests() -> None:
    history_accumulator: list[dict] = []

    for label, question, hist in QUESTIONS:
        display_q = question[:80] + "..." if len(question) > 80 else question
        print(f"\n{DIVIDER}")
        print(f"  {label}")
        print(f"  السؤال: {display_q}")
        print(DIVIDER)
        print("  البوت: ", end="", flush=True)

        tokens: list[str] = []
        sources_payload: AnswerSources | None = None

        for chunk in answer_stream(question, hist):
            if isinstance(chunk, AnswerSources):
                sources_payload = chunk
            else:
                print(chunk, end="", flush=True)
                tokens.append(chunk)

        print()  # newline after streaming

        if sources_payload and sources_payload.sources:
            print("  📚 المصادر:")
            for src in sources_payload.sources:
                q_short = src.question[:60] + "..." if len(src.question) > 60 else src.question
                print(f"     [{src.id}] {src.category} — {q_short}")
        else:
            print("  📚 المصادر: لا توجد")

        print()


if __name__ == "__main__":
    run_tests()
