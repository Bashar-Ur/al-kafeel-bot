"""Language detection utility for Arabic, English, or unknown text."""

from __future__ import annotations

import re

# Regex for Arabic Unicode blocks (standard Arabic, Arabic supplement, Arabic extended)
_ARABIC_CHAR_PATTERN = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF]")
# Regex for Latin alphabetic characters
_LATIN_CHAR_PATTERN = re.compile(r"[a-zA-Z]")


def detect_language(text: str) -> str:
    """Detect whether text is predominantly Arabic ('ar'), English ('en'), or neither ('unknown').

    Args:
        text: Input text string.

    Returns:
        'ar' | 'en' | 'unknown'
    """
    if not text or not isinstance(text, str):
        return "unknown"

    arabic_count = len(_ARABIC_CHAR_PATTERN.findall(text))
    latin_count = len(_LATIN_CHAR_PATTERN.findall(text))

    if arabic_count == 0 and latin_count == 0:
        return "unknown"

    if arabic_count >= latin_count:
        return "ar"
    return "en"
