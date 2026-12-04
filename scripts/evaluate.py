#!/usr/bin/env python3
"""Retrieval evaluation benchmark (Hit@1, Hit@5, MRR@5) for Al-Kafeel Bot.

Samples 50 diverse FAQ entries across all categories in the hybrid index,
applies rule-based Iraqi dialect & surface-form paraphrases, and measures
retrieval accuracy:
  1. Baseline (Before): Raw unnormalized query tokens (no dialect mapping,
     no Arabic light stemming, no fee/synonym expansion).
  2. Full Pipeline (After): Arabic normalization + Iraqi dialect mapping +
     colloquial/fee expansion + Hybrid Dense E5 + Stemmed BM25 + RRF.
"""

from __future__ import annotations

import io
import os
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

# Silence HuggingFace Hub warnings and progress bars in code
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

if hasattr(sys.stdout, "buffer"):
    sys.stdout = io.TextIOWrapper(
        sys.stdout.buffer, encoding="utf-8", errors="replace", write_through=True
    )

import numpy as np  # noqa: E402
from rank_bm25 import BM25Okapi  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.services.rag.hybrid_index import HybridIndex  # noqa: E402
from app.services.rag.pipeline import prepare_retrieval_query  # noqa: E402


def sample_50_faqs(documents: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Deterministically sample 50 diverse FAQs across all categories in the index."""
    by_category: dict[str, list[dict[str, Any]]] = defaultdict(list)
    seen_questions: set[str] = set()

    for doc in documents:
        q = doc["question"]
        if q not in seen_questions:
            seen_questions.add(q)
            by_category[doc["category"]].append(doc)

    sampled: list[dict[str, Any]] = []
    categories = sorted(by_category.keys())

    # Round-robin across categories picking distinct topics/questions until we have 50
    round_idx = 0
    while len(sampled) < 50:
        added_in_round = False
        for cat in categories:
            cat_docs = by_category[cat]
            # Step by 3 so we pick different topics rather than 4 templates of the same topic
            pick_pos = round_idx * 3
            if pick_pos < len(cat_docs):
                sampled.append(cat_docs[pick_pos])
                added_in_round = True
                if len(sampled) >= 50:
                    break
        if not added_in_round:
            break
        round_idx += 1

    return sampled[:50]


def paraphrase_to_dialect(question: str, idx: int) -> str:
    """Transform an MSA FAQ question into an Iraqi dialect / paraphrased student query."""
    q = question.strip()

    # 1. Replace standard interrogative openings with Iraqi dialect equivalents
    replacements = [
        (r"^كيف أستفسر عن\s+", "شلون اكدر استفسر عن "),
        (r"^ما إجراءات\s+", "شنو اجراءات "),
        (r"^أين أراجع بشأن\s+", "وين اراجع علمود "),
        (r"^هل يمكنني طلب\s+", "اكدر اطلب "),
        (r"^ما هي\s+", "شنو هي "),
        (r"^ما هو\s+", "شنو "),
        (r"^ما نوع\s+", "شنو نوع "),
        (r"^ما موعد\s+", "شوكت موعد "),
        (r"^متى تبدأ\s+", "شوكت تبدأ "),
        (r"^متى يكون\s+", "شوكت يصير "),
        (r"^كم قسط\s+", "شكد قسط "),
        (r"^كم مدة\s+", "شكد مدة "),
        (r"^كم الأقساط\s+", "شكد الاقساط "),
        (r"^هل يمكن\s+", "هل اكدر "),
    ]
    for pattern, repl in replacements:
        if re.search(pattern, q):
            q = re.sub(pattern, repl, q)
            break

    # 2. Replace common vocabulary with colloquial/orthographic variants
    q = q.replace("الأوراق", "الاوراق").replace("المستمسكات", "الاوراق والمستمسكات")
    q = q.replace("الأجور الدراسية", "القسط والاجور الدراسية")
    q = q.replace("كلمة المرور", "باسورد الحساب")

    # 3. Vary or strip the trailing "في جامعة الكفيل؟" suffix
    if idx % 3 == 0:
        q = re.sub(r"\s*في جامعة الكفيل[؟\?]?$", " بالجامعة؟", q)
    elif idx % 3 == 1:
        q = re.sub(r"\s*في جامعة الكفيل[؟\?]?$", " هسه؟", q)
    else:
        q = re.sub(r"\s*في جامعة الكفيل[؟\?]?$", " بجامعة الكفيل؟", q)

    # 4. Inject tashkeel / tatweel on every 4th query to test orthographic normalization
    if idx % 4 == 0 and len(q) > 8:
        q = q[:5] + "ـَ" + q[5:]

    return q


def evaluate_baseline_raw_bm25(
    documents: list[dict[str, Any]],
    samples: list[tuple[dict[str, Any], str]],
) -> dict[str, float]:
    """Baseline (Before): Raw unnormalized whitespace BM25 without Arabic NLP / dialect mapping."""
    raw_corpus = [doc["question"].replace("؟", "").split() for doc in documents]
    raw_bm25 = BM25Okapi(raw_corpus)

    hit1 = 0
    hit5 = 0
    mrr = 0.0

    for target_doc, paraphrased_q in samples:
        q_tokens = paraphrased_q.replace("؟", "").split()
        scores = raw_bm25.get_scores(q_tokens)
        top5_idx = np.argsort(-scores)[:5]
        top5_docs = [documents[i] for i in top5_idx]

        # Match if the retrieved FAQ has the same answer or question ID
        target_ans = target_doc["answer"]
        target_id = target_doc["id"]

        rankFound = None
        for rank, d in enumerate(top5_docs, start=1):
            if d["id"] == target_id or d["answer"] == target_ans:
                rankFound = rank
                break

        if rankFound == 1:
            hit1 += 1
        if rankFound is not None:
            hit5 += 1
            mrr += 1.0 / rankFound

    n = len(samples)
    return {
        "hit@1": hit1 / n,
        "hit@5": hit5 / n,
        "mrr@5": mrr / n,
        "hit1_count": hit1,
        "hit5_count": hit5,
    }


def evaluate_full_hybrid_pipeline(
    index: HybridIndex,
    samples: list[tuple[dict[str, Any], str]],
) -> tuple[dict[str, float], list[dict[str, Any]]]:
    """Full Pipeline (After): Arabic NLP normalization + dialect/fee expansion + Hybrid E5 + BM25 + RRF."""
    hit1 = 0
    hit5 = 0
    exact_id_hit1 = 0
    exact_id_hit5 = 0
    mrr = 0.0
    details: list[dict[str, Any]] = []

    for target_doc, paraphrased_q in samples:
        prepared_q = prepare_retrieval_query(paraphrased_q)
        hits = index.search(prepared_q, k=5)

        target_ans = target_doc["answer"]
        target_id = target_doc["id"]

        rankFound = None
        for rank, h in enumerate(hits, start=1):
            if h["id"] == target_id or h["answer"] == target_ans:
                rankFound = rank
                break

        if rankFound == 1:
            hit1 += 1
        if rankFound is not None:
            hit5 += 1
            mrr += 1.0 / rankFound

        if hits and hits[0]["id"] == target_id:
            exact_id_hit1 += 1
        if any(h["id"] == target_id for h in hits):
            exact_id_hit5 += 1

        details.append({
            "target_id": target_id,
            "category": target_doc["category"],
            "original_q": target_doc["question"],
            "paraphrased_q": paraphrased_q,
            "top1_id": hits[0]["id"] if hits else "NONE",
            "top1_q": hits[0]["question"] if hits else "NONE",
            "rank": rankFound,
        })

    n = len(samples)
    metrics = {
        "hit@1": hit1 / n,
        "hit@5": hit5 / n,
        "mrr@5": mrr / n,
        "hit1_count": hit1,
        "hit5_count": hit5,
        "exact_id_hit@1": exact_id_hit1 / n,
        "exact_id_hit@5": exact_id_hit5 / n,
    }
    return metrics, details


def main() -> None:
    index = HybridIndex()
    index.load(settings.index_storage_dir(), warm_encoder=True)

    sampled_docs = sample_50_faqs(index.documents)
    samples = [
        (doc, paraphrase_to_dialect(doc["question"], idx))
        for idx, doc in enumerate(sampled_docs)
    ]

    before = evaluate_baseline_raw_bm25(index.documents, samples)
    after, details = evaluate_full_hybrid_pipeline(index, samples)

    print("=" * 86)
    print("  AL-KAFEEL BOT — PHASE 6 RETRIEVAL EVALUATION REPORT (n = 50 Paraphrased FAQs)")
    print("=" * 86)
    print(f"  Corpus size:      {len(index.documents)} indexed FAQ documents")
    print(f"  Embedding model:  {index.model_name}")
    print(f"  Sample size:      {len(samples)} questions paraphrased with Iraqi dialect & orthographic variants")
    print("-" * 86)

    print("\n  SAMPLE PARAPHRASE PAIRS (First 15 of 50):")
    for i, d in enumerate(details[:15], start=1):
        status = f"Hit@{d['rank']}" if d["rank"] else "MISS"
        print(
            f"  {i:2d}. [{d['category']}] ({d['target_id']} -> {d['top1_id']} | {status})\n"
            f"      Original:    {d['original_q']}\n"
            f"      Paraphrased: {d['paraphrased_q']}"
        )

    print("\n" + "=" * 86)
    print("  BEFORE vs. AFTER RETRIEVAL ACCURACY COMPARISON (n = 50)")
    print("=" * 86)
    print(
        f"  {'Metric':<32} | {'Before (Raw Unnormalized)':<25} | {'After (Arabic NLP + Hybrid RRF)':<25}"
    )
    print("-" * 86)
    print(
        f"  {'Hit@1 (Correct FAQ Answer)':<32} | "
        f"{int(before['hit1_count']):2d}/50 ({before['hit@1']*100:5.1f}%)            | "
        f"{int(after['hit1_count']):2d}/50 ({after['hit@1']*100:5.1f}%)"
    )
    print(
        f"  {'Hit@5 (Correct FAQ in Top 5)':<32} | "
        f"{int(before['hit5_count']):2d}/50 ({before['hit@5']*100:5.1f}%)            | "
        f"{int(after['hit5_count']):2d}/50 ({after['hit@5']*100:5.1f}%)"
    )
    print(
        f"  {'MRR@5 (Mean Reciprocal Rank)':<32} | "
        f"{before['mrr@5']:.4f}                    | "
        f"{after['mrr@5']:.4f}"
    )
    print(
        f"  {'Exact Question-ID Hit@1 / Hit@5':<32} | "
        f"N/A                       | "
        f"{after['exact_id_hit@1']*100:5.1f}% / {after['exact_id_hit@5']*100:5.1f}%"
    )
    print("=" * 86)


if __name__ == "__main__":
    main()
