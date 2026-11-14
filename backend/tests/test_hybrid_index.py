"""Unit tests for HybridIndex and FAQ ingestion (Part B)."""

from __future__ import annotations

import tempfile
from pathlib import Path

import pytest

from app.services.rag.hybrid_index import HybridIndex
from scripts.ingest import strip_question_suffix


SAMPLE_DOCUMENTS = [
    {
        "id": "FAQ-0001",
        "category": "القبول والتسجيل",
        "question": "كيف أستفسر عن شروط القبول في جامعة الكفيل؟",
        "answer": "تُحدد التفاصيل وفق ضوابط وزارة التعليم العالي والتعليمات الجامعية للسنة الدراسية.",
    },
    {
        "id": "FAQ-0002",
        "category": "الرسوم والحسابات",
        "question": "ما هي الأجور الدراسية وطرق تسديد الرسوم في الجامعة؟",
        "answer": "تختلف الأجور بحسب الكلية والقسم ونوع الدراسة، ويتم التسديد عبر الحسابات الرسمية.",
    },
    {
        "id": "FAQ-0003",
        "category": "الامتحانات",
        "question": "كيف يمكنني تقديم اعتراض على درجة الامتحان النهائي؟",
        "answer": "يتم تقديم طلب الاعتراض إلى إدارة القسم خلال الفترة المعلنة بعد صدور النتائج.",
    },
    {
        "id": "FAQ-0004",
        "category": "الهوية الجامعية",
        "question": "ما إجراءات إصدار أو تجديد الهوية الجامعية للطلبة؟",
        "answer": "راجع شعبة شؤون الطلبة مصطحباً صورة شخصية واستمارة التسجيل المعتمدة.",
    },
]


def test_strip_question_suffix() -> None:
    """Test stripping generated question suffixes."""
    raw1 = "كيف أستفسر عن شروط القبول في جامعة الكفيل (استفسار إضافي 1)؟"
    cleaned1, stripped1 = strip_question_suffix(raw1)
    assert stripped1 is True
    assert cleaned1 == "كيف أستفسر عن شروط القبول في جامعة الكفيل؟"
    assert "استفسار إضافي" not in cleaned1

    raw2 = "ما هي الأجور الدراسية في كلية الصيدلة؟"
    cleaned2, stripped2 = strip_question_suffix(raw2)
    assert stripped2 is False
    assert cleaned2 == raw2

    raw3 = "أين أراجع بشأن الهوية (استفسار إضافي 280)"
    cleaned3, stripped3 = strip_question_suffix(raw3)
    assert stripped3 is True
    assert cleaned3 == "أين أراجع بشأن الهوية"


def test_hybrid_index_build_save_load_search() -> None:
    """Test full lifecycle: build, save atomically, load, and search."""
    index = HybridIndex()
    index.build(SAMPLE_DOCUMENTS, batch_size=4, show_progress=False)

    assert len(index.documents) == len(SAMPLE_DOCUMENTS)
    assert index.embeddings.shape[0] == len(SAMPLE_DOCUMENTS)
    assert index.embeddings.ndim == 2
    assert index.bm25 is not None

    with tempfile.TemporaryDirectory() as tmp_dir:
        save_path = Path(tmp_dir) / "index"
        index.save(save_path)

        assert save_path.is_dir()
        assert (save_path / "embeddings.npy").is_file()
        assert (save_path / "documents.json").is_file()
        assert (save_path / "bm25.pkl").is_file()
        assert (save_path / "metadata.json").is_file()

        # Load into a fresh index instance
        loaded_index = HybridIndex()
        loaded_index.load(save_path)

        assert len(loaded_index.documents) == len(SAMPLE_DOCUMENTS)
        assert loaded_index.embeddings.shape == index.embeddings.shape
        assert loaded_index.bm25 is not None

        # Search test with Iraqi dialect
        query = "شلون اقدم اعتراض على الامتحان"
        hits = loaded_index.search(query, k=2)

        assert len(hits) == 2
        top_hit = hits[0]
        # Should rank FAQ-0003 highest (الامتحانات / اعتراض على درجة الامتحان)
        assert top_hit["id"] == "FAQ-0003"
        assert top_hit["category"] == "الامتحانات"

        # Verify hit structure and fields
        assert "dense_score" in top_hit
        assert "bm25_score" in top_hit
        assert "rrf_score" in top_hit
        assert isinstance(top_hit["dense_score"], float)
        assert isinstance(top_hit["bm25_score"], float)
        assert isinstance(top_hit["rrf_score"], float)
        assert top_hit["dense_score"] > 0.0
        assert top_hit["rrf_score"] > 0.0


def test_hybrid_index_empty_query() -> None:
    """Test empty and whitespace queries return empty list."""
    index = HybridIndex()
    index.build(SAMPLE_DOCUMENTS, batch_size=4, show_progress=False)
    assert index.search("") == []
    assert index.search("   ") == []


def test_hybrid_index_unbuilt_error() -> None:
    """Test error when searching unbuilt index."""
    index = HybridIndex()
    with pytest.raises(RuntimeError):
        index.search("استفسار")
