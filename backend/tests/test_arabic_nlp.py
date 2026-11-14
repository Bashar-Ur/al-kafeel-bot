"""Unit tests for Arabic NLP utilities (Part A)."""

from __future__ import annotations

import pytest

from app.services.arabic_nlp import (
    detect_language,
    light_stem,
    map_dialect,
    normalize_text,
    tokenize,
)


class TestNormalizeText:
    """Test text normalization rules."""

    def test_strip_diacritics_and_tatweel(self) -> None:
        raw = "جَامِعَةُ الـكَفِيلِ النَّمُوذَجِيَّةُ"
        normalized = normalize_text(raw)
        # Should remove all tashkeel and tatweel, unify ة -> ه, unify alef
        assert "َ" not in normalized
        assert "ِ" not in normalized
        assert "ُ" not in normalized
        assert "ّ" not in normalized
        assert "ـ" not in normalized
        assert normalized == "جامعه الكفيل النموذجيه"

    def test_unify_alef_forms(self) -> None:
        raw = "أحمد إبراهيم آمنة ٱستفسار"
        normalized = normalize_text(raw)
        assert normalized == "احمد ابراهيم امنه استفسار"

    def test_alef_maksura_and_teh_marbuta(self) -> None:
        raw = "مستشفى الكلية شهادة على"
        normalized = normalize_text(raw)
        assert normalized == "مستشفي الكليه شهاده علي"

    def test_digits_normalization(self) -> None:
        # Arabic-Indic and Persian digits -> ASCII
        raw = "هاتف ٠٧٨٠١٢٣٤٥٦٧ ودفعة ۰۱۲۳۴"
        normalized = normalize_text(raw)
        assert normalized == "هاتف 07801234567 ودفعه 01234"

    def test_strip_punctuation_and_preserve_spacing(self) -> None:
        raw = "هل يمكنني التقديم؟ (نعم/لا) - شكراً!"
        normalized = normalize_text(raw)
        assert "؟" not in normalized
        assert "?" not in normalized
        assert "(" not in normalized
        assert ")" not in normalized
        assert "/" not in normalized
        assert "-" not in normalized
        assert "!" not in normalized
        assert normalized == "هل يمكنني التقديم نعم لا شكرا"

    def test_lowercase_latin_and_mixed_content(self) -> None:
        raw = "قسم IT و CS في جامعة Al-Kafeel عام 2026"
        normalized = normalize_text(raw)
        assert "it" in normalized
        assert "cs" in normalized
        assert "al kafeel" in normalized
        assert "IT" not in normalized
        assert normalized == "قسم it و cs في جامعه al kafeel عام 2026"

    def test_dialect_flag_false_by_default(self) -> None:
        raw = "شلون اكدر اسجل هسه؟"
        normalized = normalize_text(raw, dialect=False)
        assert "شلون" in normalized
        assert "اكدر" in normalized
        assert "هسه" in normalized

    def test_dialect_flag_true(self) -> None:
        raw = "شلون اكدر اسجل هسه؟"
        normalized = normalize_text(raw, dialect=True)
        assert "كيف" in normalized
        assert "استطيع" in normalized
        assert "الان" in normalized

    def test_empty_and_none_handling(self) -> None:
        assert normalize_text("") == ""
        assert normalize_text("   ") == ""
        assert normalize_text(None) == ""  # type: ignore[arg-type]


class TestDialectMapping:
    """Test Iraqi and Gulf dialect mapping to MSA."""

    @pytest.mark.parametrize(
        ("dialect_input", "expected_word"),
        [
            ("شكد القسط", "كم"),
            ("شگد القسط", "كم"),
            ("شلون اسجل", "كيف"),
            ("وين التسجيل", "اين"),
            ("ليش تم الرفض", "لماذا"),
            ("شنو المطلوب", "ماذا"),
            ("اكو دوام", "يوجد"),
            ("ماكو دوام", "لا يوجد"),
            ("هسه راجعهم", "الان"),
            ("اكدر اقدم", "استطيع"),
            ("شوكت تبدي المحاضرات", "متى"),
            ("علمود شنو", "لماذا"),
            ("كلش صعب", "جدا"),
            ("وشلون ادفع", "وكيف"),
            ("وهسه اكدر", "والان"),
        ],
    )
    def test_dialect_vocabulary(self, dialect_input: str, expected_word: str) -> None:
        normalized = normalize_text(dialect_input, dialect=True)
        assert expected_word in normalized


class TestLightStemmerAndTokenizer:
    """Test light stemming and BM25 tokenization."""

    def test_light_stem_preserves_short_words(self) -> None:
        assert light_stem("قسم") == "قسم"
        assert light_stem("يوم") == "يوم"
        assert light_stem("سنة") == "سنة"

    def test_light_stem_affixes(self) -> None:
        # Definite article
        assert light_stem("القبول") == "قبول"
        assert light_stem("بالجامعه") == "جامع"
        # Plurals and suffixes
        assert light_stem("امتحانات") == "امتحان"
        assert light_stem("معلمين") == "معلم"
        assert light_stem("طالبان") == "طالب"
        assert light_stem("محاضرات") == "محاضر"

    def test_tokenize_filters_stopwords(self) -> None:
        query = "ما هي شروط القبول في جامعة الكفيل؟"
        tokens = tokenize(query)
        assert "في" not in tokens
        assert "شروط" in tokens
        assert "قبول" in tokens
        # 'جامعة' stems to 'جامع'
        assert "جامع" in tokens

    def test_tokenize_handles_dialect(self) -> None:
        query = "شلون اكدر اسجل بالموقع؟"
        tokens = tokenize(query)
        # شلون -> كيف (stopword)
        # اكدر -> استطيع
        # اسجل -> سجل or اسجل
        # بالموقع -> موقع
        assert "موقع" in tokens
        assert "استطيع" in tokens

    def test_tokenize_handles_mixed_english(self) -> None:
        query = "استفسار عن بوابة SIS الإلكترونية"
        tokens = tokenize(query)
        assert "sis" in tokens
        assert "استفسار" in tokens


class TestDetectLanguage:
    """Test language detection."""

    def test_detect_arabic(self) -> None:
        assert detect_language("كيف أستفسر عن شروط القبول؟") == "ar"
        assert detect_language("شلون اقدم على كلية الصيدلة؟") == "ar"

    def test_detect_english(self) -> None:
        assert detect_language("How do I apply to Al-Kafeel University?") == "en"
        assert detect_language("What are the tuition fees for dentistry?") == "en"

    def test_detect_mixed_queries(self) -> None:
        # Predominantly Arabic with English technical terms
        assert detect_language("ما هي متطلبات امتحان TOEFL للقبول؟") == "ar"
        # Predominantly English with an Arabic word
        assert detect_language("Where is the Al-Kafeel college located in Najaf?") == "en"

    def test_detect_unknown(self) -> None:
        assert detect_language("") == "unknown"
        assert detect_language("123456789") == "unknown"
        assert detect_language("??? !!! ---") == "unknown"
        assert detect_language(None) == "unknown"  # type: ignore[arg-type]
