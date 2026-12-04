"""Probe the configured LLM several times to see how often it fails.
Never prints the API key.

Usage (from the project root):
  backend\\.venv\\Scripts\\python.exe scripts\\llm_probe.py
  backend\\.venv\\Scripts\\python.exe scripts\\llm_probe.py --model gemini-2.5-flash --n 10
  backend\\.venv\\Scripts\\python.exe scripts\\llm_probe.py --stream
"""
import argparse
import os
import sys
import time
from collections import Counter
from pathlib import Path

import openai
from dotenv import load_dotenv
from openai import OpenAI

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ap = argparse.ArgumentParser()
ap.add_argument("--model", default=os.getenv("LLM_MODEL"))
ap.add_argument("--n", type=int, default=8, help="number of requests")
ap.add_argument("--stream", action="store_true", help="use streaming like the chat does")
ap.add_argument("--timeout", type=float, default=30)
args = ap.parse_args()

key = os.getenv("LLM_API_KEY", "")
if not key:
    sys.exit("LLM_API_KEY is empty in .env")

client = OpenAI(
    base_url=os.getenv("LLM_BASE_URL"),
    api_key=key,
    timeout=args.timeout,
    max_retries=0,
)
messages = [{"role": "user", "content": "اكتب جملة واحدة قصيرة: مرحباً بك في جامعة الكفيل."}]

print(f"model: {args.model} | requests: {args.n} | stream: {args.stream} | timeout: {args.timeout}s")
results: Counter = Counter()
for i in range(1, args.n + 1):
    t0 = time.time()
    detail = ""
    try:
        if args.stream:
            chunks = client.chat.completions.create(model=args.model, messages=messages, stream=True)
            text = "".join((c.choices[0].delta.content or "") for c in chunks if c.choices)
        else:
            reply = client.chat.completions.create(model=args.model, messages=messages)
            text = reply.choices[0].message.content or ""
        status = "OK" if text.strip() else "EMPTY"
    except openai.APIStatusError as exc:
        status, detail = f"HTTP {exc.status_code}", str(exc)[:200]
    except openai.APITimeoutError:
        status = "TIMEOUT"
    except openai.APIConnectionError as exc:
        status, detail = "CONNECTION", str(exc)[:200]
    except Exception as exc:  # noqa: BLE001 - diagnostic script
        status, detail = type(exc).__name__, str(exc)[:200]
    detail = detail.replace(key, "***")
    results[status] += 1
    print(f"{i:>2}. {status:<12} {time.time() - t0:5.1f}s  {detail}")
    time.sleep(1)

print("summary:", dict(results))
