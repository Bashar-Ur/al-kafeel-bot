#!/usr/bin/env python3
"""FAQ ingestion and hybrid index builder for Al-Kafeel Bot.

Reads data/faqs.xlsx, extracts FAQ entries from the 'FAQ' sheet,
strips auto-generated question suffixes, deduplicates entries,
generates dense embeddings and BM25 tokens, and atomically serializes
the index to backend/storage/index.
"""

from __future__ import annotations

import argparse
import logging
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

# Ensure backend root is on sys.path
REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_ROOT = REPO_ROOT / "backend"
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

import openpyxl

from app.core.config import settings
from app.services.arabic_nlp.normalizer import normalize_text
from app.services.rag.hybrid_index import HybridIndex

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("ingest")

# Regex to strip auto-generated suffixes like "(استفسار إضافي 99)" while preserving punctuation
_SUFFIX_PATTERN = re.compile(r"\s*\([^\)]*استفسار[^\)]*\)\s*([؟\?]?)")

# Regex to strip the synthetic boilerplate sentence appended to the 280 "(استفسار إضافي N)" rows
_ANSWER_SUFFIX_PATTERN = re.compile(
    r"\s*إذا كانت لديك حالة محددة،\s*اذكرها للجهة المختصة دون مشاركة كلمة المرور أو معلومات حساسة\.?\s*$"
)


def strip_question_suffix(question: str) -> tuple[str, bool]:
    """Strip auto-generated suffixes such as '(استفسار إضافي 12)' from questions.

    Returns:
        (cleaned_question, was_stripped)
    """
    cleaned, count = _SUFFIX_PATTERN.subn(r"\1", question)
    return cleaned.strip(), (count > 0)


def strip_answer_suffix(answer: str) -> str:
    """Strip auto-generated boilerplate suffix from synthetic duplicate answers."""
    cleaned = _ANSWER_SUFFIX_PATTERN.sub("", answer)
    return cleaned.strip()


def ingest_faqs(
    excel_path: Path,
    output_dir: Path,
    embedding_model: str | None = None,
) -> dict[str, Any]:
    """Ingest FAQs from Excel and build the hybrid retrieval index."""
    if not excel_path.is_file():
        raise FileNotFoundError(f"FAQ file not found: {excel_path}")

    logger.info("Opening workbook: %s", excel_path)
    wb = openpyxl.load_workbook(str(excel_path), read_only=True)

    sheet_names = wb.sheetnames
    logger.info("Discovered sheets: %s", sheet_names)

    faq_sheet_name = "FAQ"
    if faq_sheet_name not in sheet_names:
        raise ValueError(
            f"Sheet '{faq_sheet_name}' not found in {excel_path}. Available sheets: {sheet_names}"
        )

    ws = wb[faq_sheet_name]
    rows_iter = ws.iter_rows(values_only=True)

    header_row = next(rows_iter, None)
    if not header_row:
        raise ValueError(f"Sheet '{faq_sheet_name}' is empty.")

    # Detect columns by name, not position
    headers = [str(col).strip() if col is not None else "" for col in header_row]
    logger.info("Headers found in FAQ sheet: %s", headers)

    col_map = {name: idx for idx, name in enumerate(headers) if name}
    required_cols = ["ID", "الفئة", "السؤال", "الإجابة"]
    missing_cols = [c for c in required_cols if c not in col_map]
    if missing_cols:
        raise ValueError(
            f"Missing required columns in {excel_path}: {missing_cols}. Found: {headers}"
        )

    id_idx = col_map["ID"]
    cat_idx = col_map["الفئة"]
    q_idx = col_map["السؤال"]
    a_idx = col_map["الإجابة"]
    status_idx = col_map.get("حالة المحتوى")

    raw_count = 0
    stripped_count = 0
    raw_documents: list[dict[str, Any]] = []

    for row in rows_iter:
        if not row or all(cell is None for cell in row):
            continue

        raw_count += 1
        raw_id = str(row[id_idx]).strip() if row[id_idx] is not None else f"FAQ-{raw_count:04d}"
        category = str(row[cat_idx]).strip() if row[cat_idx] is not None else "عام"
        raw_question = str(row[q_idx]).strip() if row[q_idx] is not None else ""
        raw_answer = str(row[a_idx]).strip() if row[a_idx] is not None else ""
        content_status = (
            str(row[status_idx]).strip()
            if status_idx is not None and row[status_idx] is not None
            else ""
        )

        if not raw_question or not raw_answer:
            continue

        clean_question, was_stripped = strip_question_suffix(raw_question)
        if was_stripped:
            stripped_count += 1
            clean_answer = strip_answer_suffix(raw_answer)
        else:
            clean_answer = raw_answer

        norm_question = normalize_text(clean_question, dialect=False)

        raw_documents.append({
            "id": raw_id,
            "category": category,
            "question": clean_question,
            "raw_question": raw_question,
            "normalized_question": norm_question,
            "answer": clean_answer,
            "status": content_status,
        })

    wb.close()

    # Deduplicate on (normalized_question, answer)
    seen_pairs: set[tuple[str, str]] = set()
    deduped_documents: list[dict[str, Any]] = []
    duplicate_count = 0

    for doc in raw_documents:
        key = (doc["normalized_question"], doc["answer"])
        if key in seen_pairs:
            duplicate_count += 1
            continue
        seen_pairs.add(key)
        deduped_documents.append(doc)

    # Calculate statistics
    categories = Counter(d["category"] for d in deduped_documents)
    unique_answers = set(d["answer"] for d in deduped_documents)
    unique_questions = set(d["normalized_question"] for d in deduped_documents)

    stats = {
        "raw_rows_read": raw_count,
        "suffixed_questions_cleaned": stripped_count,
        "duplicates_removed": duplicate_count,
        "indexed_documents": len(deduped_documents),
        "unique_categories": len(categories),
        "unique_normalized_questions": len(unique_questions),
        "unique_answers": len(unique_answers),
    }

    # Print ingestion stats and warnings
    print("\n" + "=" * 65)
    print("           AL-KAFEEL BOT - FAQ INGESTION REPORT")
    print("=" * 65)
    print(f" Source Excel file:             {excel_path}")
    print(f" Target index directory:        {output_dir}")
    print(f" Total rows read:               {stats['raw_rows_read']}")
    print(f" Questions with suffix cleaned: {stats['suffixed_questions_cleaned']}")
    print(f" Duplicates removed:            {stats['duplicates_removed']}")
    print(f" Final indexed documents:       {stats['indexed_documents']}")
    print(f" Unique categories:             {stats['unique_categories']}")
    print(f" Unique normalized questions:   {stats['unique_normalized_questions']}")
    print(f" Unique answers:                {stats['unique_answers']}")
    print("-" * 65)
    print(" Category distribution:")
    for cat, count in categories.most_common():
        print(f"   • {cat}: {count}")
    print("-" * 65)

    if stats["unique_answers"] <= 30:
        print(" [WARNING] KNOWLEDGE BASE REPETITION DETECTED:")
        print(
            f"   The FAQ dataset contains only {stats['unique_answers']} unique answers across "
            f"{stats['indexed_documents']} rows. Answers represent repeated category-level templates "
            "rather than distinct per-question answers. Top hits in the same category will return "
            "the same answer text."
        )
        print("-" * 65)

    # Build hybrid index
    logger.info("Building hybrid index with %d documents...", len(deduped_documents))
    model = embedding_model or settings.embedding_model
    index = HybridIndex(embedding_model=model)
    index.build(deduped_documents, batch_size=64, show_progress=False)

    # Save to disk atomically
    logger.info("Saving hybrid index to %s...", output_dir)
    index.save(output_dir)

    print(f" [SUCCESS] Ingestion completed. Index saved atomically to: {output_dir}")
    print("=" * 65 + "\n")

    return stats


def main() -> None:
    """CLI entrypoint for FAQ ingestion."""
    parser = argparse.ArgumentParser(description="Ingest FAQ dataset into hybrid index.")
    parser.add_argument(
        "--file",
        type=Path,
        default=REPO_ROOT / "data" / "faqs.xlsx",
        help="Path to the Excel FAQ workbook (default: data/faqs.xlsx)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=settings.index_storage_dir(),
        help="Target index storage directory (default from settings: backend/storage/index)",
    )
    parser.add_argument(
        "--model",
        type=str,
        default=None,
        help="Sentence-transformers embedding model name (default from settings)",
    )

    args = parser.parse_args()
    ingest_faqs(args.file, args.output_dir, args.model)


if __name__ == "__main__":
    main()
