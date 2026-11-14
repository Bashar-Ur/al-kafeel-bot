"""Iraqi and Gulf dialect mapping to Modern Standard Arabic (MSA)."""

from __future__ import annotations

import re

# Phrase mappings (checked first before single-word mappings)
DIALECT_PHRASES: dict[str, str] = {
    "علمود شنو": "لماذا",
    "شكد ما": "مهما",
    "شوكت ما": "متى ما",
    "ماكو مشكله": "لا مشكله",
    "ماكو مشكلة": "لا مشكلة",
    "ما اكدر": "لا استطيع",
    "ما ادري": "لا اعلم",
    "ما اعرف": "لا اعلم",
    "ما بيه": "لا يحتوي",
    "ما بيها": "لا تحتوي",
    "ياهو منهم": "اي منهم",
    "شنو هو": "ما هو",
    "شنو هي": "ما هي",
}

# Word-level mappings (normalized keys: without tashkeel, alef unified, etc.)
DIALECT_WORDS: dict[str, str] = {
    # Questions / interrogatives
    "شكد": "كم",
    "شگد": "كم",
    "شلون": "كيف",
    "شلونك": "كيف حالك",
    "شلونكم": "كيف حالكم",
    "شلونها": "كيف هي",
    "وين": "اين",
    "لوين": "الى اين",
    "لوينها": "الى اين",
    "منين": "من اين",
    "ليش": "لماذا",
    "لويش": "لماذا",
    "شنو": "ماذا",
    "شني": "ماذا",
    "شنهو": "ماذا",
    "شكو": "ماذا يوجد",
    "شصار": "ماذا حدث",
    "شسوي": "ماذا افعل",
    "شتسوي": "ماذا تفعل",
    "شوكت": "متى",
    "اشوكت": "متى",
    "يمتى": "متى",
    "منو": "من",
    "ياهو": "اي",
    "ياها": "اي",

    # Existence / presence
    "اكو": "يوجد",
    "ماكو": "لا يوجد",

    # Time
    "هسه": "الان",
    "هسة": "الان",
    "باجر": "غدا",
    "الباجر": "غدا",
    "عكبه": "بعد غد",
    "البارحه": "امس",
    "البارحة": "امس",
    "بعدين": "لاحقا",

    # Capability / verbs
    "اكدر": "استطيع",
    "تكدر": "تستطيع",
    "نكدر": "نستطيع",
    "يكدر": "يستطيع",
    "ماكدر": "لا استطيع",
    "مكدر": "لا استطيع",
    "اريد": "اريد",
    "رايد": "اريد",
    "رايده": "اريد",
    "رايدين": "نريد",
    "دزيت": "ارسلت",
    "ادز": "ارسل",
    "تدز": "ترسل",
    "يدز": "يرسل",
    "ندز": "نرسل",
    "خابرت": "اتصلت",
    "اخابر": "اتصل",
    "تخابر": "تتصل",
    "يخابر": "يتصل",
    "اشوف": "ارى",
    "نشوف": "نرى",
    "انطيني": "اعطني",
    "انطوني": "اعطوني",
    "انطاني": "اعطاني",

    # Particles, adverbs and prepositions
    "علمود": "من اجل",
    "كلش": "جدا",
    "هواي": "كثير",
    "اهواي": "كثير",
    "شوية": "قليل",
    "شويه": "قليل",
    "خوش": "جيد",
    "مو": "ليس",
    "همين": "ايضا",
    "همينه": "ايضا",
    "بلكي": "ربما",
    "بلكت": "ربما",
    "عبالي": "ظننت",
    "مادري": "لا اعلم",
    "ماعرف": "لا اعرف",
    "هيج": "هكذا",
    "هيچ": "هكذا",
    "هيجي": "هكذا",
    "جان": "كان",
    "جانت": "كانت",
    "جانوا": "كانوا",
    "بيه": "فيه",
    "بيها": "فيها",
    "بيك": "فيك",
}


def map_dialect(text: str) -> str:
    """Map Iraqi and Gulf dialect words/phrases to Modern Standard Arabic (MSA).

    Expects cleaned or normalized input tokens where possible, but handles raw text as well.
    """
    if not text:
        return ""

    result = text

    # First replace multi-word dialect phrases
    for phrase, replacement in DIALECT_PHRASES.items():
        pattern = rf"(?<!\S){re.escape(phrase)}(?!\S)"
        result = re.sub(pattern, replacement, result)

    # Then map individual words
    words = result.split()
    mapped_words = []
    for w in words:
        if w in DIALECT_WORDS:
            mapped_words.append(DIALECT_WORDS[w])
        elif len(w) > 3 and w.startswith(("و", "ف")) and w[1:] in DIALECT_WORDS:
            prefix_char = w[0]
            mapped_words.append(f"{prefix_char}{DIALECT_WORDS[w[1:]]}")
        else:
            mapped_words.append(w)
    return " ".join(mapped_words)
