"""Retrieval-Augmented Generation (RAG) services."""

from app.services.rag.hybrid_index import HybridIndex, SearchHit
from app.services.rag.pipeline import (
    AnswerSources,
    SourceItem,
    answer_stream,
    compute_hybrid_score,
    compute_keyword_overlap,
    filter_and_deduplicate_hits,
    prepare_retrieval_query,
    warm_up,
    warmup_rag,
)

__all__ = [
    "HybridIndex",
    "SearchHit",
    "answer_stream",
    "AnswerSources",
    "SourceItem",
    "warm_up",
    "warmup_rag",
    "compute_hybrid_score",
    "compute_keyword_overlap",
    "prepare_retrieval_query",
    "filter_and_deduplicate_hits",
]
