#!/usr/bin/env python3
"""Run search tests on the hybrid index with Arabic and dialect questions.

Tests dense semantic retrieval, BM25 keyword matching, and Reciprocal Rank Fusion (RRF).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Ensure backend root is on sys.path
REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_ROOT = REPO_ROOT / "backend"
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.config import settings
from app.services.arabic_nlp import normalize_text
from app.services.rag.hybrid_index import HybridIndex

TEST_QUERIES = [
    {
        "title": "1. Standard MSA Question (القبول والتسجيل)",
        "query": "كيف أستفسر عن شروط القبول في جامعة الكفيل؟",
        "description": "Standard Modern Standard Arabic query directly matching admission FAQs.",
    },
    {
        "title": "2. Iraqi Dialect Question (شلون / اكدر / هسه / شوكت)",
        "query": "شلون اكدر اقدم على الكلية وهسه شوكت يفتح التقديم؟",
        "description": "Dialect question using common Iraqi particles (شلون = كيف, اكدر = استطيع, هسه = الان, شوكت = متى).",
    },
    {
        "title": "3. Tuition Fees Dialect Question (شكد / الرسوم)",
        "query": "شكد القسط السنوي وشلون ادفع الرسوم والاقساط؟",
        "description": "Financial query using Iraqi dialect (شكد = كم, شلون = كيف).",
    },
    {
        "title": "4. Exams & Grades Appeal Question (الامتحانات والاعتراض)",
        "query": "أين أراجع بشأن اعتراض على الدرجة والامتحانات؟",
        "description": "Academic affairs query regarding exam grades and appeal procedures.",
    },
]


def run_tests(index_dir: Path, k: int = 3) -> None:
    """Load index and run the test queries."""
    print("\n" + "=" * 75)
    print("         AL-KAFEEL BOT - HYBRID RETRIEVAL SEARCH TEST")
    print("=" * 75)
    print(f" Loading hybrid index from: {index_dir}")

    index = HybridIndex()
    index.load(index_dir)

    print(f" Index loaded successfully ({len(index.documents)} documents, model: {index.model_name})")
    print("=" * 75)

    for item in TEST_QUERIES:
        query = item["query"]
        title = item["title"]
        desc = item["description"]
        norm_q = normalize_text(query, dialect=True)

        print(f"\n>>> {title}")
        print(f"    Query:            \"{query}\"")
        print(f"    Normalized Query: \"{norm_q}\"")
        print(f"    Description:      {desc}")
        print("    " + "-" * 71)

        hits = index.search(query, k=k)
        if not hits:
            print("    [NO RESULTS FOUND]")
            continue

        for rank, hit in enumerate(hits, 1):
            print(f"    Hit #{rank}:")
            print(f"      ID:          {hit['id']}")
            print(f"      Category:    {hit['category']}")
            print(f"      Question:    {hit['question']}")
            # Wrap or truncate answer if lengthy
            ans = hit['answer']
            if len(ans) > 130:
                ans_display = ans[:127] + "..."
            else:
                ans_display = ans
            print(f"      Answer:      {ans_display}")
            print(f"      Dense Score (Cosine): {hit['dense_score']:.4f}")
            print(f"      BM25 Score:           {hit['bm25_score']:.4f}")
            print(f"      RRF Score:            {hit['rrf_score']:.6f}")

    print("\n" + "=" * 75)
    print(" [DONE] All search tests completed successfully.")
    print("=" * 75 + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Test hybrid search over FAQ index.")
    parser.add_argument(
        "--index-dir",
        type=Path,
        default=settings.index_storage_dir(),
        help="Path to index storage directory",
    )
    parser.add_argument(
        "-k",
        type=int,
        default=3,
        help="Number of top hits to display (default: 3)",
    )
    args = parser.parse_args()
    run_tests(args.index_dir, args.k)


if __name__ == "__main__":
    main()
