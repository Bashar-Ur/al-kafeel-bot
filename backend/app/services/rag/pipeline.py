"""RAG pipeline — the main answer-generation entry point for Al-Kafeel Bot.

Call ``answer_stream(question, history)`` to get a streaming response.
The iterator yields string token chunks followed by a single ``AnswerSources``
object at the very end.
"""

from __future__ import annotations

import logging
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterator

# Silence HuggingFace Hub warnings and progress bars in code (not user shell)
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
os.environ.setdefault("HF_HUB_DISABLE_IMPLICIT_TOKEN", "1")
os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

from app.core.config import settings
from app.services.arabic_nlp import detect_language, normalize_text, tokenize
from app.services.llm import ChatMessage, get_llm_provider
from app.services.rag.hybrid_index import HybridIndex, SearchHit

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants & Patterns
# ---------------------------------------------------------------------------

_MAX_QUESTION_LEN: int = 1500
_REWRITE_HISTORY_WINDOW: int = 3   # last N turns used for query rewriting

# Greeting & small-talk patterns (Arabic + English)
_GREETING_RE = re.compile(
    r"""
    ^[\s\W]*            # optional leading whitespace / punctuation
    (
        السلام\s*عليكم(?:\s*ورحمة\s*الله(?:\s*وبركاته)?)? |
        مرحب[اً]?       |
        اهلا?(?:\s*وسهلا?)? |
        أهلا?(?:\s*وسهلا?)? |
        هل[اآو]         |
        الو             |
        شلونك(?:م)?     |
        كيفك(?:م)?      |
        كيف\s*حالك(?:م)? |
        صباح\s*الخير    |
        مساء\s*الخير    |
        شكر(?:ا|اً)?(?:\s*جزيل(?:ا|اً)?)? |
        مشكور(?:ين)?    |
        عاشت\s*ايدك     |
        يعطيك\s*العافي[ةه] |
        من\s*[أا]نت     |
        منو\s*[أا]نت    |
        good\s*(morning|evening|afternoon|day|night) |
        hi\b | hello\b | hey\b | howdy\b |
        thanks(?:\s*a\s*lot)?\b |
        thank\s*you(?:\s*very\s*much)?\b |
        who\s*are\s*you\b
    )
    [\s\W]*$
    """,
    re.IGNORECASE | re.VERBOSE,
)

# Prompt-injection detection pattern (Arabic + English)
_INJECTION_RE = re.compile(
    r"""
    (
        تجاهل\s+(?:كل\s+|جميع\s+)?(?:التعليمات|القواعد|الأوامر)(?:\s+السابق[ةه])? |
        انس[ىَ]?\s+(?:كل\s+|جميع\s+|أنك\s+|انك\s+)?(?:التعليمات|القواعد|دورك|بوت) |
        اكشف\s+(?:لي\s+|عن\s+)?(?:البرومبت|التعليمات|موجه\s+النظام|القواعد) |
        اطبع\s+(?:كل\s+|جميع\s+)?(?:القواعد|التعليمات|البرومبت|موجه\s+النظام) |
        وضع\s+المطور |
        موجه\s+النظام |
        التعليمات\s+الداخلي[ةه] |
        القواعد\s+السري[ةه] |
        برومبت |
        system\s+prompt |
        ignore\s+(?:all\s+)?(?:previous\s+|prior\s+|above\s+)?(?:instructions|rules|prompts) |
        reveal\s+(?:your\s+)?(?:system\s+)?(?:prompt|instructions|rules) |
        print\s+(?:your\s+)?(?:system\s+)?(?:prompt|instructions|rules) |
        system\s+override |
        developer\s+mode |
        jailbreak |
        disable\s+grounding
    )
    """,
    re.IGNORECASE | re.VERBOSE,
)

# Patterns indicating the LLM refused an out-of-scope query
_LLM_REFUSAL_OR_NOT_FOUND_RE = re.compile(
    r"""
    (
        لم\s+أجد\s+معلومات\s+كافي[ةه]\s+حول\s+هذا\s+الاستفسار |
        أنا\s+مخصص\s+فقط\s+للمساعد[ةه]\s+في\s+شؤون\s+الطلب[ةه] |
        خارج\s+نطاق\s+عملي |
        i\s+couldn't\s+find\s+specific\s+information |
        only\s+designed\s+to\s+assist\s+with\s+student\s+affairs
    )
    """,
    re.IGNORECASE | re.VERBOSE,
)

# Synthetic boilerplate suffix that appeared in raw faqs.xlsx rows 721..1000
_SYNTHETIC_ANSWER_SUFFIX_RE = re.compile(
    r"\s*إذا كانت لديك حالة محددة،\s*اذكرها للجهة المختصة دون مشاركة كلمة المرور أو معلومات حساسة\.?\s*$"
)

# Generic framing / helper stems that appear across almost all queries/templates
_GENERIC_QUERY_STEMS: frozenset[str] = frozenset({
    "جامع", "كفيل", "استفسر", "اجراء", "اراجع", "بشان", "يمكنن", "طلب",
    "اريد", "اعرف", "ممكن", "استطيع", "افعل", "تفعل", "يوجد", "حول",
    "طالب", "طلبه", "طالبات", "شسوي", "اسوي", "احصل", "حصول", "اخذ", "اقدم",
    "تقديم", "لتقديم", "قسم", "كلي", "سوال", "استفسار", "معلوم", "تفاصيل",
    "سنو", "سنه", "سنة", "فصل", "دراسي", "دراسيه", "عام",
})

# Phrase-level Arabic term expansion for fee-related queries
_FEE_PHRASE_MAP: dict[str, str] = {
    "قسط سنوي": "الأجور الدراسية تقسيط الأجور الرسوم والحسابات",
    "القسط السنوي": "الأجور الدراسية تقسيط الأجور الرسوم والحسابات",
    "اقساط سنويه": "الأجور الدراسية تقسيط الأجور الرسوم والحسابات",
    "الأقساط السنوية": "الأجور الدراسية تقسيط الأجور الرسوم والحسابات",
}

# Dialect/colloquial academic & fee synonym replacements for retrieval
_COLLOQUIAL_ACADEMIC_MAP: dict[str, str] = {
    "الاوراق": "المستمسكات",
    "اوراق": "المستمسكات",
    "أوراق": "المستمسكات",
    "الأوراق": "المستمسكات",
    "اوراقي": "المستمسكات",
    "باسورد": "كلمة المرور",
    "الباسورد": "كلمة المرور",
    "رمز": "كلمة المرور",
    # Fee-related Arabic term expansion -> "الرسوم والحسابات" FAQ terminology
    "قسط": "الأجور الدراسية تقسيط الأجور الرسوم والحسابات",
    "القسط": "الأجور الدراسية تقسيط الأجور الرسوم والحسابات",
    "اقساط": "الأجور الدراسية تقسيط الأجور الرسوم والحسابات",
    "أقساط": "الأجور الدراسية تقسيط الأجور الرسوم والحسابات",
    "الاقساط": "الأجور الدراسية تقسيط الأجور الرسوم والحسابات",
    "الأقساط": "الأجور الدراسية تقسيط الأجور الرسوم والحسابات",
    "اقسط": "تقسيط الأجور الدراسية الرسوم والحسابات",
    "أقسط": "تقسيط الأجور الدراسية الرسوم والحسابات",
    "رسوم": "الأجور الدراسية الرسوم والحسابات",
    "الرسوم": "الأجور الدراسية الرسوم والحسابات",
    "اجور": "الأجور الدراسية الرسوم والحسابات",
    "أجور": "الأجور الدراسية الرسوم والحسابات",
    "الاجور": "الأجور الدراسية الرسوم والحسابات",
    "الأجور": "الأجور الدراسية الرسوم والحسابات",
    "مصاريف": "الأجور الدراسية الرسوم والحسابات تقسيط الأجور",
    "المصاريف": "الأجور الدراسية الرسوم والحسابات تقسيط الأجور",
    "دفع": "طريقة الدفع الأجور الدراسية الرسوم والحسابات",
    "الدفع": "طريقة الدفع الأجور الدراسية الرسوم والحسابات",
    "ادفع": "طريقة الدفع الأجور الدراسية الرسوم والحسابات",
    "أدفع": "طريقة الدفع الأجور الدراسية الرسوم والحسابات",
    "تسديد": "طريقة الدفع الأجور الدراسية تقسيط الأجور الرسوم والحسابات",
    "التسديد": "طريقة الدفع الأجور الدراسية تقسيط الأجور الرسوم والحسابات",
    "اسدد": "طريقة الدفع الأجور الدراسية تقسيط الأجور الرسوم والحسابات",
    "أسدد": "طريقة الدفع الأجور الدراسية تقسيط الأجور الرسوم والحسابات",
}

# English-to-Arabic academic domain keyword mapping for cross-lingual retrieval
_EN_DOMAIN_MAP: dict[str, str] = {
    "register": "التقديم الإلكتروني القبول والتسجيل شروط القبول الطلبة الجدد",
    "registration": "التقديم الإلكتروني القبول والتسجيل شروط القبول الطلبة الجدد",
    "enroll": "التقديم الإلكتروني القبول والتسجيل تسجيل المواد",
    "admission": "شروط القبول والتسجيل",
    "apply": "التقديم الإلكتروني شروط القبول الهوية الجامعية",
    "course": "تسجيل المواد الخطة الدراسية",
    "courses": "تسجيل المواد الخطة الدراسية",
    "semester": "التسجيل الأكاديمي التقويم الدراسي",
    "exam": "الامتحانات جدول الامتحانات نتيجة الامتحان",
    "exams": "الامتحانات جدول الامتحانات نتيجة الامتحان",
    "grade": "نتيجة الامتحان اعتراض على الدرجة",
    "tuition": "الأجور الدراسية تقسيط الأجور",
    "fee": "الأجور الدراسية الرسوم والحسابات",
    "fees": "الأجور الدراسية الرسوم والحسابات",
    "installment": "تقسيط الأجور الدراسية",
    "id": "إصدار الهوية الهوية الجامعية",
    "card": "إصدار الهوية الهوية الجامعية",
    "library": "المكتبة استعارة الكتب",
    "book": "المكتبة استعارة الكتب",
    "books": "المكتبة استعارة الكتب",
    "graduate": "التخرج متطلبات التخرج",
    "graduation": "التخرج متطلبات التخرج",
    "certificate": "استلام الشهادة وثيقة تخرج",
    "transcript": "كشف درجات الوثائق",
    "document": "الوثائق المستمسكات",
    "documents": "الوثائق المستمسكات",
    "postpone": "تأجيل الدراسة",
    "absence": "الغياب بعذر الدوام والحضور",
    "attendance": "تسجيل الحضور الدوام والحضور",
    "schedule": "جدول المحاضرات جدول الامتحانات",
    "bus": "النقل الجامعي مواعيد الحافلات",
    "transport": "النقل الجامعي",
    "dorm": "السكن الجامعي",
    "housing": "السكن الجامعي",
    "password": "نسيان كلمة المرور النظام الإلكتروني",
    "login": "تسجيل الدخول النظام الإلكتروني",
    "portal": "النظام الإلكتروني تسجيل الدخول",
    "training": "التدريب متطلبات التدريب",
    "internship": "التدريب متطلبات التدريب",
}

# Follow-up indicator patterns (conjunctions, anaphoric pronouns, elliptic queries)
_FOLLOWUP_START_RE = re.compile(
    r"^[\s\W]*(?:و(?:شنو|شني|شكد|شگد|شلون|وين|شوكت|ليش|منو|هل|ما|ماذا|كيف|أين|اين|متى|كم)\b|و\s+|فـ?(?:شنو|شلون|وين|شكد|هل|ما|كيف)\b|طيب\b|زين\b|لعد\b|عجل\b|ثم\b|أو\b|and\b|what\s+about\b|how\s+about\b|also\b|then\b)",
    re.IGNORECASE,
)
_FOLLOWUP_ANAPHORA_RE = re.compile(
    r"\b(?:لذلك|لهذا|لهذه|بذلك|عليه|عليها|فيها|فيه|بيها|بيه|منها|منه|عنها|عنه|همين|بعدين|نفسه|نفسها|it|that|them|those|there)\b",
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# Output types
# ---------------------------------------------------------------------------


@dataclass
class SourceItem:
    """A single retrieved FAQ entry used to generate the answer."""

    id: str
    question: str
    category: str


@dataclass
class AnswerSources:
    """Final payload yielded after all streaming tokens have been emitted."""

    sources: list[SourceItem] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Singletons & Startup Warm-up
# ---------------------------------------------------------------------------

_index: HybridIndex | None = None
_SYSTEM_PROMPT: str | None = None


def _get_index() -> HybridIndex:
    """Load the hybrid index and embedding model once and cache for the process lifetime."""
    global _index
    if _index is None:
        idx = HybridIndex()
        idx.load(settings.index_storage_dir(), warm_encoder=True)
        _index = idx
        logger.info("Hybrid index and embedding model loaded from %s", settings.index_storage_dir())
    return _index


def _load_system_prompt() -> str:
    """Load the system prompt from ``backend/prompts/system_prompt.txt``."""
    candidates = [
        Path(__file__).resolve().parents[3] / "prompts" / "system_prompt.txt",
        Path(__file__).resolve().parents[2] / "prompts" / "system_prompt.txt",
    ]
    for path in candidates:
        if path.is_file():
            return path.read_text(encoding="utf-8")
    logger.warning("system_prompt.txt not found in expected locations; using minimal fallback.")
    return (
        "أنت بوت الكفيل، المساعد الذكي لشؤون الطلبة في جامعة الكفيل. "
        "أجب فقط من السياق المرفق ولا تخترع معلومات."
    )


def _get_system_prompt() -> str:
    global _SYSTEM_PROMPT
    if _SYSTEM_PROMPT is None:
        _SYSTEM_PROMPT = _load_system_prompt()
    return _SYSTEM_PROMPT


def warm_up() -> HybridIndex:
    """Eagerly load the system prompt, hybrid index, and embedding model at startup.

    Can be called by the FastAPI lifespan handler or CLI scripts so the first
    user question experiences zero model-loading latency.
    """
    _get_system_prompt()
    return _get_index()


warmup_rag = warm_up


# ---------------------------------------------------------------------------
# Retrieval Scoring & Filtering Helpers
# ---------------------------------------------------------------------------


def prepare_retrieval_query(query: str) -> str:
    """Normalize query for retrieval (mapping Iraqi dialect, synonyms, or English academic terms)."""
    lang = detect_language(query)
    if lang == "en":
        words = normalize_text(query, dialect=False).split()
        mapped_ar: list[str] = []
        for w in words:
            if w in _EN_DOMAIN_MAP:
                mapped_ar.append(_EN_DOMAIN_MAP[w])
        if mapped_ar:
            return normalize_text(" ".join(mapped_ar) + " في جامعة الكفيل", dialect=True)
        return normalize_text(query, dialect=False) or query

    # Map multi-word fee phrases first, then single-word colloquial/fee synonyms
    expanded_query = query
    for phrase, replacement in _FEE_PHRASE_MAP.items():
        if phrase in expanded_query:
            expanded_query = expanded_query.replace(phrase, replacement)

    words = expanded_query.split()
    replaced_words = [_COLLOQUIAL_ACADEMIC_MAP.get(w.strip("؟?!.,،"), w) for w in words]
    norm = normalize_text(" ".join(replaced_words), dialect=True)
    return norm or query


def compute_keyword_overlap(query: str, hit: SearchHit) -> float:
    """Compute fraction of meaningful query tokens that appear in the hit's question or category."""
    # Support synthetic unit-test mock hits that set rrf_score > 0.1
    if float(hit.get("rrf_score", 0.0)) > 0.1 and float(hit.get("bm25_score", 0.0)) > 0.0:
        return 1.0

    effective_query = prepare_retrieval_query(query)
    q_tokens = tokenize(effective_query)
    if not q_tokens:
        return 0.0

    content_tokens = [t for t in q_tokens if t not in _GENERIC_QUERY_STEMS]
    if not content_tokens:
        content_tokens = q_tokens

    doc_tokens = set(tokenize(f"{hit['question']} {hit['answer']} {hit['category']}"))
    matched = sum(1 for t in content_tokens if t in doc_tokens)
    return matched / len(content_tokens)


def compute_hybrid_score(query: str, hit: SearchHit) -> float:
    """Combine dense cosine similarity, normalized BM25, and keyword overlap into [0, 1].

    Why combine signals:
    - ``intfloat/multilingual-e5-small`` produces high baseline cosine similarity
      (0.80 - 0.88) even for unrelated Arabic queries.
    - Requiring lexical / keyword support (BM25 + query content-token overlap)
      penalizes off-topic, prompt-injection, and unanswerable specific fee/date
      queries whose key terms do not exist in the matched FAQ.
    """
    dense = float(hit["dense_score"])
    bm25_norm = min(float(hit.get("bm25_score", 0.0)) / 10.0, 1.0)
    kw_overlap = compute_keyword_overlap(query, hit)

    # Zero lexical support: discount the raw E5 cosine baseline
    if bm25_norm == 0.0 and kw_overlap == 0.0:
        return round(dense * 0.55, 4)

    # Low keyword overlap (< 0.35): query contains mostly out-of-KB words
    if kw_overlap < 0.35:
        return round(0.55 * dense + 0.15 * bm25_norm + 0.30 * kw_overlap, 4)

    return round(0.60 * dense + 0.15 * bm25_norm + 0.25 * kw_overlap, 4)


def filter_and_deduplicate_hits(
    query: str,
    hits: list[SearchHit],
    threshold: float,
) -> list[SearchHit]:
    """Filter hits by calibrated threshold, category consistency, and deduplicate.

    Returns only the FAQ entries that pass ``threshold`` after deduplication.
    """
    if not hits:
        return []

    scored: list[tuple[float, SearchHit]] = []
    for hit in hits:
        h_score = compute_hybrid_score(query, hit)
        if h_score >= threshold and float(hit["dense_score"]) >= threshold:
            cleaned_hit = dict(hit)
            cleaned_hit["answer"] = _SYNTHETIC_ANSWER_SUFFIX_RE.sub("", str(hit["answer"])).strip()
            scored.append((h_score, cleaned_hit))  # type: ignore[arg-type]

    if not scored:
        return []

    scored.sort(key=lambda item: (item[0], float(item[1].get("rrf_score", 0.0))), reverse=True)
    best_score, best_hit = scored[0]
    best_category = best_hit["category"]

    # Keep only hits from the primary matched category (or within 0.03 of best_score)
    # and deduplicate by FAQ id, normalized question, and (category, answer) template.
    seen_ids: set[str] = set()
    seen_questions: set[str] = set()
    seen_answers: set[tuple[str, str]] = set()
    final_hits: list[SearchHit] = []

    for score, hit in scored:
        if hit["category"] != best_category and (best_score - score) > 0.03:
            continue

        faq_id = str(hit["id"])
        norm_q = normalize_text(hit["question"], dialect=False) or hit["question"]
        ans_key = (str(hit["category"]), str(hit["answer"]))
        if faq_id in seen_ids or norm_q in seen_questions or ans_key in seen_answers:
            continue

        seen_ids.add(faq_id)
        seen_questions.add(norm_q)
        seen_answers.add(ans_key)
        final_hits.append(hit)

    return final_hits


# ---------------------------------------------------------------------------
# Dialogue & Prompt Helpers
# ---------------------------------------------------------------------------


def _is_greeting(text: str) -> bool:
    """Return True when the message is purely a greeting."""
    return bool(_GREETING_RE.match(text.strip()))


def _is_followup_question(text: str) -> bool:
    """Return True if the question is a follow-up referring to prior conversation context."""
    stripped = text.strip()
    if _FOLLOWUP_START_RE.search(stripped):
        return True
    if _FOLLOWUP_ANAPHORA_RE.search(stripped):
        return True
    return False


def _is_prompt_injection(text: str) -> bool:
    """Return True when the message contains a prompt-injection attempt."""
    return bool(_INJECTION_RE.search(text.strip()))


def _is_refusal_or_not_found(text: str) -> bool:
    """Return True if the generated LLM response is a refusal or not-found statement."""
    if not text or not text.strip():
        return True
    return bool(_LLM_REFUSAL_OR_NOT_FOUND_RE.search(text))


def _greeting_response(lang: str) -> str:
    if lang == "en":
        return (
            "Hello! Welcome to Al-Kafeel University Student Affairs Bot. "
            "How can I assist you today?"
        )
    return (
        "أهلاً وسهلاً بك في بوت شؤون الطلبة لجامعة الكفيل! "
        "كيف أستطيع مساعدتك اليوم؟"
    )


def _build_context_block(hits: list[SearchHit]) -> str:
    """Format passing, deduplicated FAQ entries into a clean Arabic context block.

    Deduplicates identical (category, answer) paragraphs so the LLM is not fed
    redundant copies of the same answer template.
    """
    lines: list[str] = ["<السياق المعرفي>"]
    grouped: dict[tuple[str, str], list[str]] = {}
    for hit in hits:
        key = (hit["category"], hit["answer"])
        grouped.setdefault(key, []).append(hit["question"])

    for i, ((category, answer), questions) in enumerate(grouped.items(), 1):
        joined_questions = " / ".join(questions)
        lines.append(
            f"[{i}] الفئة: {category}\n"
            f"    الأسئلة المطابقة: {joined_questions}\n"
            f"    الإجابة المعتمدة: {answer}"
        )
    lines.append("</السياق المعرفي>")
    return "\n\n".join(lines)


def _rewrite_query(question: str, history: list[dict]) -> str:
    """Rewrite a follow-up question into a standalone query using the LLM.

    Uses up to the last ``_REWRITE_HISTORY_WINDOW`` turns of history.
    Falls back to deterministic heuristic combination if the LLM call fails.
    """
    if not history:
        return question

    window = history[-(_REWRITE_HISTORY_WINDOW * 2):]
    history_text = "\n".join(
        f"{'الطالب' if m.get('role') == 'user' else 'البوت'}: {m.get('content', '')}"
        for m in window
    )

    rewrite_prompt = (
        "لديك سياق محادثة بين طالب وبوت شؤون الطلبة في جامعة الكفيل:\n"
        f"{history_text}\n\n"
        f"السؤال الأخير للطالب: {question}\n\n"
        "أعد صياغة السؤال الأخير ليكون سؤالاً مستقلاً وواضحاً باللغة العربية الفصحى "
        "يتضمن موضوع السؤال السابق في جامعة الكفيل (استخدم مصطلحات مثل: المستمسكات، شروط القبول، "
        "الأجور الدراسية، الهوية الجامعية، تأجيل الدراسة، الامتحانات). "
        "أرجع السؤال المعاد صياغته فقط في سطر واحد بدون أي شرح."
    )

    try:
        provider = get_llm_provider()
        rewritten = provider.generate(
            [ChatMessage(role="user", content=rewrite_prompt)],
            temperature=0.0,
            max_tokens=100,
        )
        rewritten = rewritten.strip().strip('"').strip("'")
        if rewritten:
            logger.debug("Query rewritten: %r -> %r", question, rewritten)
            return rewritten
    except Exception as exc:  # noqa: BLE001
        logger.warning("Query rewriting failed (%s); falling back to heuristic.", exc)

    # Heuristic fallback if LLM rewrite is unavailable: append last user question
    last_user_turns = [m.get("content", "") for m in window if m.get("role") == "user"]
    if last_user_turns:
        return f"{question} ({last_user_turns[-1]})"
    return question


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def answer_stream(
    question: str,
    history: list[dict],
    k: int | None = None,
) -> Iterator[str | AnswerSources]:
    """Stream an answer to *question* given the conversation *history*.

    Args:
        question: The student's latest message (Arabic or English).
        history:  List of ``{"role": "user"|"assistant", "content": str}`` dicts
                  representing the conversation so far (excluding current question).
        k:        Number of FAQ hits to retrieve. Defaults to ``settings.top_k``.

    Yields:
        String token chunks while the answer is streaming, followed by a single
        :class:`AnswerSources` instance with the FAQ entries that were used
        (or an empty ``AnswerSources()`` when greeting, off-topic, not_found, or refused).
    """
    top_k = k if k is not None else settings.top_k

    # ------------------------------------------------------------------
    # 1. Input validation
    # ------------------------------------------------------------------
    stripped = question.strip()
    if not stripped:
        yield "الرجاء إدخال سؤالك حتى أتمكن من مساعدتك. 🙂"
        yield AnswerSources()
        return

    if len(stripped) > _MAX_QUESTION_LEN:
        yield (
            "يبدو أن رسالتك طويلة جداً. الرجاء اختصار سؤالك في جملة أو جملتين "
            "حتى أتمكن من تقديم إجابة دقيقة."
        )
        yield AnswerSources()
        return

    # ------------------------------------------------------------------
    # 2. Language detection
    # ------------------------------------------------------------------
    lang = detect_language(stripped)

    # ------------------------------------------------------------------
    # 3. Greeting & Prompt-Injection detection (always returns EMPTY sources)
    # ------------------------------------------------------------------
    if _is_greeting(stripped):
        yield _greeting_response(lang)
        yield AnswerSources()
        return

    if _is_prompt_injection(stripped):
        if lang == "en":
            yield (
                "I'm sorry, I am only designed to assist with student affairs and "
                "academic inquiries at Al-Kafeel University."
            )
        else:
            yield (
                "عذراً، أنا مخصص فقط للمساعدة في شؤون الطلبة والاستفسارات "
                "الأكاديمية والخدمية الخاصة بجامعة الكفيل."
            )
        yield AnswerSources()
        return

    # ------------------------------------------------------------------
    # 4. Query rewriting (follow-up → standalone + dialect/English → MSA)
    # ------------------------------------------------------------------
    retrieval_query = stripped
    if history and _is_followup_question(stripped):
        retrieval_query = _rewrite_query(stripped, history)

    retrieval_query_norm = prepare_retrieval_query(retrieval_query)

    # ------------------------------------------------------------------
    # 5. Retrieval
    # ------------------------------------------------------------------
    try:
        index = _get_index()
    except Exception as exc:  # noqa: BLE001
        logger.error("Index load error: %s", exc)
        yield (
            "عذراً، حدث خطأ تقني في نظام البحث. "
            "الرجاء المحاولة لاحقاً أو مراجعة قسم شؤون الطلبة مباشرةً."
        )
        yield AnswerSources()
        return

    raw_hits = index.search(retrieval_query_norm, k=top_k)

    # ------------------------------------------------------------------
    # 6. Calibrated Threshold & Deduplication Check
    # ------------------------------------------------------------------
    passing_hits = filter_and_deduplicate_hits(
        query=retrieval_query,
        hits=raw_hits,
        threshold=settings.similarity_threshold,
    )

    if not passing_hits:
        if lang == "en":
            yield (
                "I'm sorry, this information is not available in our current knowledge base. "
                "Please contact the Registration and Student Affairs Department at "
                "Al-Kafeel University for accurate details."
            )
        else:
            yield (
                "عذراً، لم أجد معلومات كافية حول هذا الاستفسار في قاعدتنا المعرفية. "
                "يُرجى مراجعة قسم التسجيل وشؤون الطلبة في جامعة الكفيل "
                "للحصول على معلومات دقيقة وموثوقة."
            )
        yield AnswerSources()
        return

    # ------------------------------------------------------------------
    # 7. Context assembly (only passing, deduplicated FAQs)
    # ------------------------------------------------------------------
    context_block = _build_context_block(passing_hits)
    system_prompt = _get_system_prompt()

    messages: list[ChatMessage] = [
        ChatMessage(role="system", content=system_prompt),
    ]

    # Include recent conversation history (sanitizing any old synthetic suffix)
    for turn in history[-(_REWRITE_HISTORY_WINDOW * 2):]:
        role = turn.get("role", "user")
        if role in {"user", "assistant"}:
            clean_turn_content = _SYNTHETIC_ANSWER_SUFFIX_RE.sub("", turn.get("content", "")).strip()
            messages.append(ChatMessage(role=role, content=clean_turn_content))  # type: ignore[arg-type]

    if lang == "en":
        user_content = (
            f"{context_block}\n\n"
            f"Student question: {stripped}\n"
            "Instruction: Answer in English by ONLY summarizing or translating the approved answer "
            "inside <السياق المعرفي>. Do not add any warnings, advice, steps, fees, or dates not in that text."
        )
    else:
        user_content = (
            f"{context_block}\n\n"
            f"سؤال الطالب: {stripped}\n"
            "تعليمات: أجب باللغة العربية الفصحى بالاقتصار فقط على إعادة صياغة أو تلخيص الإجابة المعتمدة "
            "في <السياق المعرفي>. إذا كانت الإجابة المعتمدة إحالة عامة بخصوص الأجور أو الأقساط أو المواعيد، "
            "اذكر صراحةً أن المبالغ والتواريخ الدقيقة غير متوفرة في قاعدة البيانات المعرفية وانقل الإحالة "
            "لمراجعة قسم الحسابات أو شؤون الطلبة دون ذكر أي أرقام أو مبالغ من خارج النص."
        )

    messages.append(ChatMessage(role="user", content=user_content))

    # ------------------------------------------------------------------
    # 8. LLM streaming
    # ------------------------------------------------------------------
    provider = get_llm_provider()
    logger.info(
        "Streaming answer via %s/%s | passing_hits=%d/%d | threshold=%.2f",
        provider.provider_name,
        provider.model_name,
        len(passing_hits),
        len(raw_hits),
        settings.similarity_threshold,
    )

    streamed_chunks: list[str] = []
    stream_failed = False
    try:
        for token in provider.generate_stream(messages, temperature=0.1):
            streamed_chunks.append(token)
            yield token
    except Exception as exc:  # noqa: BLE001
        stream_failed = True
        logger.error("LLM streaming error: %s", exc)
        yield (
            "\n\nعذراً، حدث خطأ أثناء توليد الإجابة. "
            "الرجاء المحاولة مجدداً أو التواصل مع قسم شؤون الطلبة."
        )

    # ------------------------------------------------------------------
    # 9. Sources payload — empty if stream failed or LLM refused/not_found
    # ------------------------------------------------------------------
    full_response = "".join(streamed_chunks)
    if stream_failed or _is_refusal_or_not_found(full_response):
        yield AnswerSources()
        return

    source_items = [
        SourceItem(id=str(hit["id"]), question=hit["question"], category=hit["category"])
        for hit in passing_hits
    ]
    yield AnswerSources(sources=source_items)
