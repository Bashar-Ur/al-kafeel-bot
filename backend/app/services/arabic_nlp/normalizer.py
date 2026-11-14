"""Text normalization utilities for Arabic and mixed Arabic/English content.

NOTE: These transformations are intended solely for search matching, indexing,
and query processing. They should NEVER be applied to stored original answers.
"""

from __future__ import annotations

import re

from app.services.arabic_nlp.dialect import map_dialect

# Regex matching Arabic diacritics (tashkeel: fathatan, dammatan, kasratan, fatha, damma, kasra, shadda, sukun, dagger alef, quranic marks)
_TASHKEEL_REGEX = re.compile(r"[\u064B-\u0652\u0653-\u065F\u0670\u06D6-\u06ED]")

# Tatweel (kashida) character
_TATWEEL_CHAR = "\u0640"

# Character unification mapping:
# - Alef variants: أ, إ, آ, ٱ -> ا
# - Alef maksura: ى -> ي
# - Teh marbuta: ة -> ه
# - Persian / keyboard variations: ک -> ك, ی -> ي
_CHAR_TRANS_MAP = str.maketrans({
    "\u0623": "\u0627",  # أ -> ا
    "\u0625": "\u0627",  # إ -> ا
    "\u0622": "\u0627",  # آ -> ا
    "\u0671": "\u0627",  # ٱ -> ا
    "\u0649": "\u064A",  # ى -> ي
    "\u0629": "\u0647",  # ة -> ه
    "\u06A9": "\u0643",  # ک -> ك
    "\u06CC": "\u064A",  # ی -> ي
})

# Digit mapping: Arabic-Indic (٠-٩) and Eastern Arabic/Persian (۰-۹) -> 0-9
_DIGIT_TRANS_MAP = str.maketrans(
    "٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹",
    "01234567890123456789",
)

# Regex matching any character that is NOT a Unicode word character or whitespace, plus underscores
_PUNCTUATION_REGEX = re.compile(r"[^\w\s]|_")

# Regex to collapse multiple whitespace runs
_WHITESPACE_REGEX = re.compile(r"\s+")


def normalize_text(text: str, dialect: bool = False) -> str:
    """Normalize text for search matching and indexing.

    Args:
        text: Raw input string (Arabic, English, or mixed).
        dialect: If True, map Iraqi/Gulf dialect expressions to MSA.

    Returns:
        Normalized lowercase string with punctuation removed, diacritics stripped,
        and unified letter and digit representations.
    """
    if not text or not isinstance(text, str):
        return ""

    # 1. Lowercase Latin characters
    cleaned = text.lower()

    # 2. Remove tatweel (kashida)
    cleaned = cleaned.replace(_TATWEEL_CHAR, "")

    # 3. Remove Arabic diacritics (tashkeel)
    cleaned = _TASHKEEL_REGEX.sub("", cleaned)

    # 4. Unify alef forms, alef maksura, teh marbuta, and keyboard variants
    cleaned = cleaned.translate(_CHAR_TRANS_MAP)

    # 5. Map Arabic-Indic and Persian digits to ASCII 0-9
    cleaned = cleaned.translate(_DIGIT_TRANS_MAP)

    # 6. Strip punctuation and symbols (replace with space to preserve word boundaries)
    cleaned = _PUNCTUATION_REGEX.sub(" ", cleaned)

    # 7. Collapse whitespace runs
    cleaned = _WHITESPACE_REGEX.sub(" ", cleaned).strip()

    # 8. Apply dialect mapping if requested
    if dialect:
        cleaned = map_dialect(cleaned)
        # Collapse whitespace again in case dialect expansion introduced spaces
        cleaned = _WHITESPACE_REGEX.sub(" ", cleaned).strip()

    return cleaned
