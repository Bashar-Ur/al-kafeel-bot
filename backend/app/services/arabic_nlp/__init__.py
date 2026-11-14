"""Arabic Natural Language Processing utilities for Al-Kafeel Bot.

Provides text normalization (matching only), Iraqi/Gulf dialect mapping to MSA,
light Arabic stemming and tokenization for BM25, and language detection.
"""

from app.services.arabic_nlp.detector import detect_language
from app.services.arabic_nlp.dialect import map_dialect
from app.services.arabic_nlp.normalizer import normalize_text
from app.services.arabic_nlp.stemmer import light_stem, tokenize

__all__ = [
    "detect_language",
    "light_stem",
    "map_dialect",
    "normalize_text",
    "tokenize",
]
