"""Hybrid retrieval index combining dense semantic embeddings and sparse BM25 with RRF."""

from __future__ import annotations

import json
import logging
import os
import pickle
import shutil
from pathlib import Path
from typing import Any, TypedDict

# Silence HuggingFace Hub warnings and progress bars in code (before importing HF libraries)
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
os.environ.setdefault("HF_HUB_DISABLE_IMPLICIT_TOKEN", "1")
os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

import numpy as np
from rank_bm25 import BM25Okapi
from sentence_transformers import SentenceTransformer

for _noisy_logger in ("huggingface_hub", "sentence_transformers", "transformers", "urllib3"):
    logging.getLogger(_noisy_logger).setLevel(logging.ERROR)

from app.core.config import settings
from app.services.arabic_nlp.normalizer import normalize_text
from app.services.arabic_nlp.stemmer import tokenize

logger = logging.getLogger(__name__)


class SearchHit(TypedDict):
    """Result structure returned by HybridIndex.search."""

    id: str
    category: str
    question: str
    answer: str
    dense_score: float
    bm25_score: float
    rrf_score: float


class HybridIndex:
    """In-memory hybrid retrieval index (dense sentence-transformers + BM25Okapi).

    Fuses dense cosine similarity ranks and BM25 keyword ranks using Reciprocal Rank Fusion (RRF).
    """

    def __init__(self, embedding_model: str | None = None) -> None:
        self.model_name = embedding_model or settings.embedding_model
        self._encoder: SentenceTransformer | None = None
        self.documents: list[dict[str, Any]] = []
        self.embeddings: np.ndarray = np.empty((0, 0), dtype=np.float32)
        self.bm25: BM25Okapi | None = None
        self.corpus_tokens: list[list[str]] = []

    def _get_encoder(self) -> SentenceTransformer:
        """Lazily initialize the sentence-transformers encoder."""
        if self._encoder is None:
            logger.info("Loading embedding model: %s", self.model_name)
            try:
                self._encoder = SentenceTransformer(self.model_name, local_files_only=True)
            except Exception:
                self._encoder = SentenceTransformer(self.model_name)
        return self._encoder

    def _prepare_text_for_embedding(self, text: str) -> str:
        """Add model-specific prefix if required (e.g. 'query: ' for e5 models)."""
        prefix = "query: " if "e5" in self.model_name.lower() else ""
        return f"{prefix}{text}"

    def build(
        self,
        documents: list[dict[str, Any]],
        batch_size: int = 64,
        show_progress: bool = True,
    ) -> None:
        """Build the dense embeddings and BM25 index from a list of documents.

        Each document should have at least:
        - 'id': str
        - 'category': str
        - 'question': str (original question)
        - 'answer': str (original answer)
        - 'normalized_question': optional str (pre-normalized question)

        Args:
            documents: List of FAQ document dictionaries.
            batch_size: Embedding batch size.
            show_progress: Whether to show progress bars.
        """
        if not documents:
            raise ValueError("Cannot build index from an empty document list.")

        self.documents = []
        texts_to_embed: list[str] = []
        self.corpus_tokens = []

        for doc in documents:
            doc_copy = dict(doc)
            # Ensure normalized_question exists
            if not doc_copy.get("normalized_question"):
                doc_copy["normalized_question"] = normalize_text(
                    doc_copy["question"],
                    dialect=False,
                )
            self.documents.append(doc_copy)

            # E5 embedding uses the normalized question
            norm_q = doc_copy["normalized_question"]
            texts_to_embed.append(self._prepare_text_for_embedding(norm_q))

            # BM25 tokenization (normalized + dialect + stopword removal + light stem)
            tokens = tokenize(doc_copy["question"])
            self.corpus_tokens.append(tokens)

        # 1. Dense embeddings
        encoder = self._get_encoder()
        encoded = encoder.encode(
            texts_to_embed,
            batch_size=batch_size,
            normalize_embeddings=True,
            show_progress_bar=show_progress,
        )
        self.embeddings = np.asarray(encoded, dtype=np.float32)

        # 2. Sparse BM25
        self.bm25 = BM25Okapi(self.corpus_tokens)
        logger.info(
            "Built hybrid index with %d documents (embedding dim: %d)",
            len(self.documents),
            self.embeddings.shape[1] if self.embeddings.ndim > 1 else 0,
        )

    def save(self, directory: str | Path) -> None:
        """Atomically serialize the index files to the specified directory.

        Saves:
        - embeddings.npy
        - documents.json
        - bm25.pkl
        - metadata.json

        Args:
            directory: Target directory (e.g. backend/storage/index).
        """
        if len(self.documents) == 0 or self.embeddings.size == 0 or self.bm25 is None:
            raise RuntimeError("Cannot save an unbuilt or empty index.")

        target_dir = Path(directory).resolve()
        target_dir.parent.mkdir(parents=True, exist_ok=True)

        temp_dir = target_dir.parent / f"{target_dir.name}_tmp_{os.getpid()}"
        if temp_dir.exists():
            shutil.rmtree(temp_dir, ignore_errors=True)
        temp_dir.mkdir(parents=True, exist_ok=True)

        try:
            # 1. Save dense embeddings
            np.save(temp_dir / "embeddings.npy", self.embeddings)

            # 2. Save documents list
            docs_file = temp_dir / "documents.json"
            with open(docs_file, "w", encoding="utf-8") as f:
                json.dump(self.documents, f, ensure_ascii=False, indent=2)

            # 3. Save BM25 index
            bm25_file = temp_dir / "bm25.pkl"
            with open(bm25_file, "wb") as f:
                pickle.dump(self.bm25, f, protocol=pickle.HIGHEST_PROTOCOL)

            # 4. Save metadata
            meta_file = temp_dir / "metadata.json"
            meta = {
                "embedding_model": self.model_name,
                "document_count": len(self.documents),
                "embedding_dim": int(self.embeddings.shape[1]),
            }
            with open(meta_file, "w", encoding="utf-8") as f:
                json.dump(meta, f, ensure_ascii=False, indent=2)

            # Atomic swap on Windows/POSIX
            if target_dir.exists():
                backup_dir = target_dir.parent / f"{target_dir.name}_old_{os.getpid()}"
                if backup_dir.exists():
                    shutil.rmtree(backup_dir, ignore_errors=True)
                os.rename(target_dir, backup_dir)
                os.rename(temp_dir, target_dir)
                shutil.rmtree(backup_dir, ignore_errors=True)
            else:
                os.rename(temp_dir, target_dir)

            logger.info("Successfully saved hybrid index to %s", target_dir)
        except Exception:
            if temp_dir.exists():
                shutil.rmtree(temp_dir, ignore_errors=True)
            raise

    def load(self, directory: str | Path, warm_encoder: bool = True) -> None:
        """Load the index files from the specified directory.

        Args:
            directory: Directory containing saved index files.
            warm_encoder: If True, also initialize the embedding model immediately.
        """
        source_dir = Path(directory).resolve()
        if not source_dir.is_dir():
            raise FileNotFoundError(f"Index directory does not exist: {source_dir}")

        emb_file = source_dir / "embeddings.npy"
        docs_file = source_dir / "documents.json"
        bm25_file = source_dir / "bm25.pkl"

        if not emb_file.exists() or not docs_file.exists() or not bm25_file.exists():
            raise FileNotFoundError(
                f"Missing required index files in {source_dir}. "
                f"Expected embeddings.npy, documents.json, and bm25.pkl."
            )

        # 1. Load documents
        with open(docs_file, "r", encoding="utf-8") as f:
            self.documents = json.load(f)

        # 2. Load embeddings
        self.embeddings = np.load(emb_file)

        # 3. Load BM25
        with open(bm25_file, "rb") as f:
            self.bm25 = pickle.load(f)

        # 4. Load metadata if present
        meta_file = source_dir / "metadata.json"
        if meta_file.exists():
            with open(meta_file, "r", encoding="utf-8") as f:
                meta = json.load(f)
                if meta.get("embedding_model"):
                    self.model_name = meta["embedding_model"]

        # 5. Warm up the embedding encoder at load time so first query has zero model-load delay
        if warm_encoder:
            self._get_encoder()

        logger.info(
            "Loaded hybrid index from %s (%d documents, embedding dim %d)",
            source_dir,
            len(self.documents),
            self.embeddings.shape[1] if self.embeddings.ndim > 1 else 0,
        )

    def search(self, query: str, k: int = 5, rrf_k: int = 60) -> list[SearchHit]:
        """Perform hybrid search over the index.

        Args:
            query: The user query string.
            k: Number of top results to return.
            rrf_k: Reciprocal Rank Fusion smoothing constant (default: 60).

        Returns:
            List of SearchHit dicts with id, category, question, answer, dense_score,
            bm25_score, rrf_score.
        """
        if not query or not query.strip():
            return []

        if len(self.documents) == 0 or self.embeddings.size == 0 or self.bm25 is None:
            raise RuntimeError("HybridIndex is not loaded or built.")

        k = max(1, min(k, len(self.documents)))

        # --- 1. Dense retrieval ---
        # Normalize with dialect for matching
        norm_query = normalize_text(query, dialect=True)
        query_for_embed = self._prepare_text_for_embedding(norm_query or query)

        encoder = self._get_encoder()
        query_vec = encoder.encode(
            [query_for_embed],
            normalize_embeddings=True,
            show_progress_bar=False,
        )[0].astype(np.float32)

        # Dot product of normalized vectors equals cosine similarity
        dense_scores: np.ndarray = np.dot(self.embeddings, query_vec)
        dense_ranks = np.argsort(-dense_scores)
        dense_rank_pos = np.empty_like(dense_ranks)
        dense_rank_pos[dense_ranks] = np.arange(1, len(dense_ranks) + 1)

        # --- 2. Sparse BM25 retrieval ---
        query_tokens = tokenize(query)
        if query_tokens:
            bm25_scores = np.asarray(self.bm25.get_scores(query_tokens), dtype=np.float32)
        else:
            bm25_scores = np.zeros(len(self.documents), dtype=np.float32)

        bm25_ranks = np.argsort(-bm25_scores)
        bm25_rank_pos = np.empty_like(bm25_ranks)
        bm25_rank_pos[bm25_ranks] = np.arange(1, len(bm25_ranks) + 1)

        # --- 3. Reciprocal Rank Fusion ---
        rrf_scores = 1.0 / (rrf_k + dense_rank_pos)
        bm25_matched = bm25_scores > 0
        if np.any(bm25_matched):
            rrf_scores[bm25_matched] += 1.0 / (rrf_k + bm25_rank_pos[bm25_matched])

        top_indices = np.argsort(-rrf_scores)[:k]

        results: list[SearchHit] = []
        for idx in top_indices:
            doc = self.documents[idx]
            results.append(
                SearchHit(
                    id=doc["id"],
                    category=doc["category"],
                    question=doc["question"],
                    answer=doc["answer"],
                    dense_score=round(float(dense_scores[idx]), 4),
                    bm25_score=round(float(bm25_scores[idx]), 4),
                    rrf_score=round(float(rrf_scores[idx]), 6),
                )
            )

        return results
