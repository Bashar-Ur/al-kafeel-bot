"""Interactive terminal chat with Al-Kafeel Bot (streaming).

Usage (from repo root):
    backend\\.venv\\Scripts\\python.exe scripts/chat_cli.py

Type your question in Arabic or English and press Enter.
Type 'خروج', 'exit', or 'quit' to exit.
"""

from __future__ import annotations

import io
import os
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Silence HuggingFace Hub warnings and progress bars in code
# ---------------------------------------------------------------------------
os.environ.setdefault("PYTHONIOENCODING", "utf-8")
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
os.environ.setdefault("HF_HUB_DISABLE_IMPLICIT_TOKEN", "1")
os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

# ---------------------------------------------------------------------------
# Path setup — make ``backend/`` importable regardless of cwd
# ---------------------------------------------------------------------------
_REPO_ROOT = Path(__file__).resolve().parents[1]
_BACKEND_DIR = _REPO_ROOT / "backend"
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

if hasattr(sys.stdout, "buffer"):
    sys.stdout = io.TextIOWrapper(
        sys.stdout.buffer, encoding="utf-8", errors="replace", write_through=True
    )
if hasattr(sys.stdin, "buffer"):
    sys.stdin = io.TextIOWrapper(sys.stdin.buffer, encoding="utf-8", errors="replace")

from app.services.rag.pipeline import AnswerSources, answer_stream, warm_up  # noqa: E402

# ---------------------------------------------------------------------------
# ANSI helpers
# ---------------------------------------------------------------------------
_BOLD = "\033[1m"
_CYAN = "\033[96m"
_GREEN = "\033[92m"
_YELLOW = "\033[93m"
_DIM = "\033[2m"
_RESET = "\033[0m"


def _banner() -> None:
    print(f"\n{_BOLD}{_CYAN}{'=' * 60}{_RESET}")
    print(f"{_BOLD}{_CYAN}  بوت الكفيل — Al-Kafeel University Student Affairs Bot{_RESET}")
    print(f"{_BOLD}{_CYAN}{'=' * 60}{_RESET}")
    print(f"{_DIM}  اكتب سؤالك بالعربية أو الإنجليزية واضغط Enter.{_RESET}")
    print(f"{_DIM}  للخروج اكتب: خروج  أو  exit  أو  quit{_RESET}")
    print(f"{_BOLD}{_CYAN}{'=' * 60}{_RESET}\n")


def _print_sources(sources_payload: AnswerSources | None) -> None:
    print(f"\n{_DIM}{'─' * 50}{_RESET}")
    if not sources_payload or not sources_payload.sources:
        print(f"{_DIM}📚 المصادر المستخدمة: [] (لا توجد){_RESET}")
    else:
        print(f"{_DIM}📚 المصادر المستخدمة ({len(sources_payload.sources)}):{_RESET}")
        for src in sources_payload.sources:
            print(
                f"{_DIM}  [{src.id}] {src.category} — {src.question[:70]}...{_RESET}"
                if len(src.question) > 70
                else f"{_DIM}  [{src.id}] {src.category} — {src.question}{_RESET}"
            )
    print(f"{_DIM}{'─' * 50}{_RESET}\n")


def _chat_loop() -> None:
    # Load the embedding model and hybrid index once at startup
    warm_up()
    _banner()
    history: list[dict[str, str]] = []

    while True:
        try:
            print(f"{_BOLD}{_GREEN}الطالب >{_RESET} ", end="", flush=True)
            raw_line = sys.stdin.readline()
            if not raw_line:
                print(f"\n{_DIM}وداعاً! إلى اللقاء. 👋{_RESET}\n")
                break
            user_input = raw_line.strip()
        except (EOFError, KeyboardInterrupt):
            print(f"\n{_DIM}وداعاً! إلى اللقاء. 👋{_RESET}\n")
            break

        if not user_input:
            continue

        exit_words = {"خروج", "exit", "quit", "q"}
        if user_input.lower() in exit_words:
            print(f"\n{_DIM}وداعاً! إلى اللقاء. 👋{_RESET}\n")
            break

        # Echo input when running non-interactively (piped stdin)
        if not sys.stdin.isatty():
            print(user_input, flush=True)

        # Stream answer
        print(f"\n{_BOLD}{_CYAN}البوت >{_RESET} ", end="", flush=True)
        full_answer: list[str] = []
        sources_payload: AnswerSources | None = None

        try:
            for chunk in answer_stream(user_input, history):
                if isinstance(chunk, AnswerSources):
                    sources_payload = chunk
                else:
                    print(chunk, end="", flush=True)
                    full_answer.append(chunk)
        except Exception as exc:  # noqa: BLE001
            print(f"\n{_YELLOW}[خطأ: {exc}]{_RESET}", flush=True)

        print()  # newline after streaming

        # Print sources (including empty [] when not_found/off-topic/greeting/refusal)
        _print_sources(sources_payload)

        # Update history only for substantive in-scope turns backed by FAQ sources
        if full_answer and sources_payload and sources_payload.sources:
            history.append({"role": "user", "content": user_input})
            history.append({"role": "assistant", "content": "".join(full_answer)})


if __name__ == "__main__":
    _chat_loop()
