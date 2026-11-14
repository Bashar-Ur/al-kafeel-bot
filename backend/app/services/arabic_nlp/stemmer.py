"""Arabic light stemmer and tokenization for BM25 retrieval."""

from __future__ import annotations

import re

from app.services.arabic_nlp.normalizer import normalize_text

# Arabic stopwords (stored in normalized form without diacritics and with unified alefs)
ARABIC_STOPWORDS: frozenset[str] = frozenset({
    "في", "من", "على", "الى", "عن", "مع", "هذا", "هذه", "هولاء", "ذلك", "تلك",
    "التي", "الذي", "الذين", "اللاتي", "اللواتي", "اللذين", "كان", "كانت", "يكون",
    "تكون", "كانوا", "ان", "لم", "لن", "لا", "ما", "هو", "هي", "هم", "هن",
    "انت", "انتم", "نحن", "انا", "او", "ثم", "حتى", "بل", "لكن", "غير", "كل",
    "بعض", "عند", "لدي", "لدى", "منذ", "اذا", "اذ", "لو", "لولا", "كيف", "كم",
    "اين", "متى", "اي", "ماذا", "لماذا", "هل", "قد", "فقط", "بين", "دون", "حول",
    "خلال", "نحو", "تجاه", "ضد", "معظم", "سوي", "سوى", "مثل", "كذلك", "ايضا",
    "هناك", "هنالك", "اما", "ام", "بينما", "حيث", "حيثما", "كانما", "ليت", "لعل",
    "الي", "ذاته", "ذاتها", "نفسه", "نفسها", "جميع", "اكثر", "اقل",
})

# Basic English stopwords for mixed queries
ENGLISH_STOPWORDS: frozenset[str] = frozenset({
    "a", "an", "the", "in", "on", "at", "of", "for", "to", "with", "by",
    "from", "is", "are", "was", "were", "it", "this", "that", "and", "or",
    "be", "as", "do", "does", "did", "have", "has", "can", "could", "how",
    "what", "where", "when", "who", "which", "why",
})

# Arabic prefixes to strip in light stemming (ordered by precedence)
_COMPOUND_PREFIXES: tuple[str, ...] = ("وال", "بال", "فال", "كال", "ولل")
_SIMPLE_PREFIXES: tuple[str, ...] = ("ال", "لل")

# Arabic suffixes to strip in light stemming (ordered by descending length)
_SUFFIXES_3: tuple[str, ...] = ("هما", "تما", "تان", "تين")
_SUFFIXES_2: tuple[str, ...] = ("هم", "هن", "كم", "كن", "نا", "ها", "ات", "ون", "ين", "ان", "وا", "تم", "يه")
_SUFFIXES_1: tuple[str, ...] = ("ه", "ي", "ك")

# Regex to check if token is Arabic letters only
_ARABIC_LETTERS_REGEX = re.compile(r"^[\u0621-\u064A]+$")


def light_stem(word: str) -> str:
    """Apply light stemming to an Arabic word while preserving roots.

    Words 3 characters or shorter are never stemmed.
    Prefixes ('وال', 'ال', 'لل' ...) and suffixes ('ات', 'ون', 'ين', 'ه', 'ي' ...)
    are stripped only when the remaining stem has at least 3 characters.
    """
    if len(word) <= 3:
        return word

    # Only apply Arabic affix stripping to Arabic alphabetic tokens
    if not _ARABIC_LETTERS_REGEX.match(word):
        return word

    stem = word

    # 1. Strip prefixes
    if stem.startswith(_COMPOUND_PREFIXES) and len(stem) - 3 >= 3:
        stem = stem[3:]
    elif stem.startswith(_SIMPLE_PREFIXES) and len(stem) - 2 >= 3:
        stem = stem[2:]

    # 2. Strip suffixes
    if stem.endswith(_SUFFIXES_3) and len(stem) - 3 >= 3:
        stem = stem[:-3]
    elif stem.endswith(_SUFFIXES_2) and len(stem) - 2 >= 3:
        stem = stem[:-2]
    elif stem.endswith(_SUFFIXES_1) and len(stem) - 1 >= 3:
        stem = stem[:-1]

    return stem


def tokenize(text: str) -> list[str]:
    """Tokenize text for BM25 indexing and retrieval.

    Process:
    1. Normalize text with Iraqi/Gulf dialect mapping enabled (dialect=True).
    2. Split into whitespace-delimited tokens.
    3. Filter out Arabic and English stopwords and single-character tokens.
    4. Apply light Arabic stemming to Arabic words.

    Args:
        text: Input query or document string.

    Returns:
        List of stemmed search tokens.
    """
    if not text or not isinstance(text, str):
        return []

    # 1. Normalize with dialect mapping
    normalized = normalize_text(text, dialect=True)
    if not normalized:
        return []

    tokens: list[str] = []
    for raw_token in normalized.split():
        # Skip single-character tokens
        if len(raw_token) <= 1:
            continue

        # Skip stopwords
        if raw_token in ARABIC_STOPWORDS or raw_token in ENGLISH_STOPWORDS:
            continue

        # Light stemming
        stemmed = light_stem(raw_token)
        if stemmed and stemmed not in ARABIC_STOPWORDS:
            tokens.append(stemmed)

    return tokens
