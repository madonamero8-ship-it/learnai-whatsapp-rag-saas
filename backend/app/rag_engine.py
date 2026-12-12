"""Bilingual Arabic + English RAG Engine, Hallucination Guard & AI Cost Controller.

Pure-Python BM25 + character-trigram hybrid retriever designed for Arabic Gulf/Egyptian
queries and English support questions, with deterministic `[doc#id]` citations,
hallucination refusal, booking-intent extraction, and per-request FinOps budget guard.
"""

from __future__ import annotations

import math
import re
import time
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

# Pricing per 1,000,000 tokens (USD) — transparent FinOps reference table
MODEL_PRICING_PER_1M: dict[str, dict[str, float]] = {
    "gpt-4o-mini": {"input": 0.15, "output": 0.60},
    "gemini-2.5-flash": {"input": 0.10, "output": 0.40},
    "claude-3.5-haiku": {"input": 0.80, "output": 4.00},
    "ollama-qwen2.5-local": {"input": 0.00, "output": 0.00},
}

ARABIC_DIACRITICS_RE = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED\u0640]")
NON_WORD_RE = re.compile(r"[^\w\u0600-\u06FF]+", re.UNICODE)
ARABIC_CHAR_RE = re.compile(r"[\u0600-\u06FF]")

ARABIC_STOPWORDS = {
    "في", "من", "علي", "الي", "عن", "هل", "ما", "ماذا", "كيف", "هو", "هي",
    "ان", "لا", "نعم", "مع", "او", "هذا", "هذه", "ذلك", "تلك", "لو", "ممكن",
    "اريد", "ابي", "عايز", "عاوز", "عندكم", "عندك", "لديكم", "اليوم", "جدا",
    "اي", "كل", "بعد", "قبل", "حتي", "لكن", "بس", "وش", "ايه", "ايش", "سمحت", "فضلك", "شكرا", "مرحبا", "السلام", "عليكم", "اهلا", "هلا",
}

ENGLISH_STOPWORDS = {
    "the", "is", "are", "was", "were", "a", "an", "and", "or", "for", "to",
    "of", "in", "on", "at", "with", "do", "does", "you", "your", "i", "we",
    "can", "could", "would", "please", "what", "how", "when", "where", "about",
    "have", "has", "hi", "hello", "hey", "thanks", "me", "my", "our", "this",
    "that", "it", "be", "there", "any",
}

# Domain concept expansions used only as secondary boost (never alone for unrelated topics)
CONCEPT_LEXICON: dict[str, set[str]] = {
    "hours": {"مواعيد", "ساعات", "فتح", "تفتحون", "فاتحين", "شغالين", "دوام", "العمل", "hours", "open", "schedule", "timing"},
    "price": {"سعر", "اسعار", "تكلفه", "بكم", "بكام", "رسوم", "كشف", "price", "pricing", "cost", "fee", "fees"},
    "location": {"عنوان", "موقع", "فرع", "فروع", "مكان", "فين", "وين", "location", "address", "branch", "branches"},
    "shipping": {"توصيل", "شحن", "مندوب", "طلب", "شحنه", "shipping", "delivery", "courier", "dispatch"},
    "returns": {"استرجاع", "ارجاع", "استبدال", "ضمان", "مرجع", "return", "returns", "refund", "exchange", "warranty"},
    "insurance": {"تامين", "تغطيه", "بوبا", "التعاونيه", "ميدغلف", "insurance", "bupa", "coverage", "medical"},
    "payment": {"دفع", "تقسيط", "تابي", "تمارا", "فيزا", "مدي", "كاش", "payment", "installment", "tabby", "tamara", "visa"},
    "booking": {"حجز", "احجز", "موعد", "مواعيد", "حجوزات", "الغاء", "تعديل", "book", "booking", "appointment", "reserve"},
    "dental": {"اسنان", "تنظيف", "تبييض", "تقويم", "جير", "حشو", "dental", "teeth", "cleaning", "whitening"},
    "derma": {"ليزر", "جلديه", "بشره", "ازاله", "شعر", "نضاره", "dermatology", "laser", "skin", "facial"},
}

BOOKING_INTENT_KEYWORDS = {
    "احجز", "حجز", "موعد", "حجوزات", "نحجز", "ابي احجز", "عايز احجز", "اريد حجز",
    "book", "booking", "appointment", "reserve", "schedule", "slot",
}

SERVICE_HINT_PATTERNS: list[tuple[str, str]] = [
    ("تنظيف", "تنظيف وتلميع الأسنان / Dental Scaling & Polishing"),
    ("تبييض", "تبييض الأسنان بالليزر / Laser Teeth Whitening"),
    ("اسنان", "استشارة وكشف الأسنان / Dental Consultation"),
    ("dental", "Dental Consultation & Cleaning"),
    ("cleaning", "Dental Scaling & Polishing"),
    ("ليزر", "جلسة إزالة الشعر بالليزر / Laser Hair Removal Session"),
    ("بشره", "جلسة نضارة البشرة والجلدية / Dermatology Skin Care"),
    ("جلديه", "استشارة الجلدية والتجميل / Dermatology Consultation"),
    ("laser", "Laser Dermatology Session"),
    ("dermatology", "Dermatology Consultation"),
]


class BudgetExceededError(RuntimeError):
    """Raised when the configured daily AI USD budget cap is exceeded."""


@dataclass
class DocRecord:
    id: int
    title: str
    category: str
    language: str
    content: str
    tags: str = ""


@dataclass
class RetrievedChunk:
    doc_id: int
    title: str
    category: str
    score: float
    excerpt: str
    lexical_hits: int


@dataclass
class RAGResult:
    request_id: str
    query: str
    language: Literal["ar", "en"]
    answer: str
    grounded: bool
    refusal_reason: str | None
    faithfulness_score: float
    booking_intent: bool
    suggested_service: str | None
    citations: list[dict]
    model_used: str
    fallback_triggered: bool
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    cost_usd: float
    latency_ms: float


def detect_language(text: str) -> Literal["ar", "en"]:
    arabic_count = len(ARABIC_CHAR_RE.findall(text))
    alpha_count = sum(1 for ch in text if ch.isalpha())
    if alpha_count == 0:
        return "ar" if arabic_count > 0 else "en"
    return "ar" if (arabic_count / alpha_count) >= 0.25 else "en"


def normalize_arabic(text: str) -> str:
    """Normalize Arabic orthographic variants and strip diacritics/tatweel."""
    cleaned = ARABIC_DIACRITICS_RE.sub("", text)
    cleaned = (
        cleaned.replace("أ", "ا")
        .replace("إ", "ا")
        .replace("آ", "ا")
        .replace("ٱ", "ا")
        .replace("ة", "ه")
        .replace("ى", "ي")
        .replace("ؤ", "و")
        .replace("ئ", "ي")
    )
    return cleaned.lower()


def light_stem(token: str) -> str:
    """Lightweight bilingual stemmer for Arabic & English retrieval recall."""
    if not token:
        return token
    if ARABIC_CHAR_RE.search(token):
        # Strip common Arabic prefixes
        for prefix in ("وال", "بال", "كال", "فال", "لل", "ال"):
            if token.startswith(prefix) and len(token) - len(prefix) >= 3:
                token = token[len(prefix):]
                break
        else:
            if len(token) >= 5 and token[0] in {"و", "ب", "ف", "ل"}:
                token = token[1:]
        # Strip common Arabic plural/possessive suffixes
        for suffix in ("ات", "ون", "ين", "هم", "كم", "ها"):
            if token.endswith(suffix) and len(token) - len(suffix) >= 3:
                token = token[:-len(suffix)]
                break
        return token

    # English light stemming
    for suffix in ("ings", "ing", "ies", "ed", "es", "s"):
        if token.endswith(suffix) and len(token) - len(suffix) >= 3:
            if suffix == "ies":
                return token[:-3] + "y"
            return token[:-len(suffix)]
    return token


def tokenize(text: str, *, remove_stopwords: bool = True) -> list[str]:
    norm = normalize_arabic(text)
    raw_tokens = [t for t in NON_WORD_RE.split(norm) if len(t) >= 2]
    tokens: list[str] = []
    for raw in raw_tokens:
        if remove_stopwords and (raw in ARABIC_STOPWORDS or raw in ENGLISH_STOPWORDS):
            continue
        stemmed = light_stem(raw)
        if remove_stopwords and (stemmed in ARABIC_STOPWORDS or stemmed in ENGLISH_STOPWORDS):
            continue
        if len(stemmed) >= 2:
            tokens.append(stemmed)
    return tokens


def extract_concepts(text: str) -> set[str]:
    norm = normalize_arabic(text)
    raw_set = {t for t in NON_WORD_RE.split(norm) if len(t) >= 2}
    stemmed_set = {light_stem(t) for t in raw_set}
    combined = raw_set | stemmed_set
    matched: set[str] = set()
    for concept, words in CONCEPT_LEXICON.items():
        if combined & words:
            matched.add(concept)
    return matched


def char_trigrams(tokens: Sequence[str]) -> set[str]:
    grams: set[str] = set()
    for tok in tokens:
        if len(tok) < 3:
            grams.add(tok)
        else:
            for idx in range(len(tok) - 2):
                grams.add(tok[idx : idx + 3])
    return grams


def detect_booking_intent(query: str) -> tuple[bool, str | None]:
    norm = normalize_arabic(query)
    raw_tokens = set(NON_WORD_RE.split(norm))
    has_intent = any(
        (kw in norm if " " in kw else kw in raw_tokens) for kw in BOOKING_INTENT_KEYWORDS
    )
    suggested_service: str | None = None
    if has_intent:
        for pattern, label in SERVICE_HINT_PATTERNS:
            if pattern in norm:
                suggested_service = label
                break
        if suggested_service is None:
            suggested_service = "استشارة عامة / General Consultation"
    return has_intent, suggested_service


def estimate_tokens(text: str) -> int:
    """Estimate token count accounting for Arabic vs English token density."""
    if not text:
        return 0
    ar_chars = len(ARABIC_CHAR_RE.findall(text))
    other_chars = max(0, len(text) - ar_chars)
    return max(1, int(math.ceil(ar_chars / 2.2 + other_chars / 4.0)))


def compute_cost_usd(model_name: str, prompt_tokens: int, completion_tokens: int) -> float:
    pricing = MODEL_PRICING_PER_1M.get(model_name, MODEL_PRICING_PER_1M["gpt-4o-mini"])
    cost = (prompt_tokens * pricing["input"] + completion_tokens * pricing["output"]) / 1_000_000.0
    return round(cost, 6)


def _best_excerpt(doc_content: str, query_tokens: set[str], query_trigrams: set[str]) -> str:
    sentences = [s.strip() for s in re.split(r"[\n\.؟!]+", doc_content) if len(s.strip()) >= 8]
    if not sentences:
        return doc_content[:260].strip()

    scored: list[tuple[float, int, str]] = []
    for idx, sent in enumerate(sentences):
        s_tokens = tokenize(sent)
        s_set = set(s_tokens)
        tok_overlap = len(query_tokens & s_set)
        tri_overlap = len(query_trigrams & char_trigrams(s_tokens))
        score = tok_overlap * 3.0 + tri_overlap * 0.35
        scored.append((score, idx, sent))

    scored.sort(key=lambda item: (-item[0], item[1]))
    top_sentences = sorted(scored[:2], key=lambda item: item[1])
    excerpt = " — ".join(item[2] for item in top_sentences)
    return excerpt[:340]


def retrieve_documents(
    query: str,
    documents: Sequence[DocRecord],
    *,
    top_k: int = 3,
    min_score: float = 0.22,
) -> list[RetrievedChunk]:
    """Retrieve grounded documents using BM25 + trigram overlap + concept boost."""
    if not documents:
        return []

    q_tokens = tokenize(query)
    if not q_tokens:
        return []

    q_set = set(q_tokens)
    q_trigrams = char_trigrams(q_tokens)
    q_concepts = extract_concepts(query)

    # Precompute document token lists and DF for BM25
    doc_data: list[tuple[DocRecord, list[str], set[str], set[str], set[str], set[str]]] = []
    df: dict[str, int] = {}
    total_len = 0

    for doc in documents:
        title_toks = tokenize(doc.title)
        tag_toks = tokenize(doc.tags)
        body_toks = tokenize(doc.content)
        all_toks = title_toks + tag_toks + body_toks
        total_len += len(all_toks)
        unique_toks = set(all_toks)
        for tok in unique_toks:
            df[tok] = df.get(tok, 0) + 1
        doc_concepts = extract_concepts(f"{doc.title} {doc.tags} {doc.content}")
        doc_data.append(
            (doc, all_toks, set(title_toks), set(tag_toks), char_trigrams(all_toks), doc_concepts)
        )

    n_docs = len(documents)
    avgdl = max(1.0, total_len / n_docs)
    k1 = 1.5
    b = 0.75

    ranked: list[RetrievedChunk] = []
    for doc, all_toks, title_set, tag_set, d_trigrams, doc_concepts in doc_data:
        tf: dict[str, int] = {}
        for tok in all_toks:
            tf[tok] = tf.get(tok, 0) + 1

        bm25 = 0.0
        lexical_hits = 0
        title_hits = 0
        tag_hits = 0

        for qt in q_set:
            freq = tf.get(qt, 0)
            if freq > 0:
                lexical_hits += 1
                idf = math.log((n_docs - df.get(qt, 0) + 0.5) / (df.get(qt, 0) + 0.5) + 1.0)
                denom = freq + k1 * (1.0 - b + b * (len(all_toks) / avgdl))
                bm25 += idf * ((freq * (k1 + 1.0)) / denom)
            if qt in title_set:
                title_hits += 1
            if qt in tag_set:
                tag_hits += 1

        # Character trigram recall against query trigrams
        tri_recall = (len(q_trigrams & d_trigrams) / len(q_trigrams)) if q_trigrams else 0.0
        query_coverage = lexical_hits / len(q_set)
        concept_overlap = len(q_concepts & doc_concepts)

        # Hallucination prevention gate:
        # Must have real lexical hit OR strong trigram alignment (prevents out-of-domain false matches)
        if lexical_hits == 0 and tri_recall < 0.34:
            continue

        # If query has 2+ distinctive content words and zero lexical hits, require higher trigram match
        if len(q_set) >= 3 and lexical_hits == 0 and tri_recall < 0.45:
            continue

        # Normalize score to [0.0, 1.0]
        bm25_norm = 1.0 - math.exp(-bm25 / 3.2)
        title_boost = min(0.22, title_hits * 0.11)
        tag_boost = min(0.14, tag_hits * 0.07)
        concept_boost = min(0.14, concept_overlap * 0.07) if (lexical_hits > 0 or tri_recall >= 0.34) else 0.0

        score = min(
            0.99,
            round(
                0.42 * bm25_norm
                + 0.26 * query_coverage
                + 0.22 * tri_recall
                + title_boost
                + tag_boost
                + concept_boost,
                4,
            ),
        )

        # Extra strictness against single-word accidental overlap on long out-of-domain queries
        if len(q_set) >= 4 and lexical_hits <= 1 and tri_recall < 0.24 and concept_overlap == 0:
            continue

        if score >= min_score:
            ranked.append(
                RetrievedChunk(
                    doc_id=doc.id,
                    title=doc.title,
                    category=doc.category,
                    score=score,
                    excerpt=_best_excerpt(doc.content, q_set, q_trigrams),
                    lexical_hits=lexical_hits,
                )
            )

    ranked.sort(key=lambda item: (-item.score, item.doc_id))
    return ranked[:top_k]


def run_grounded_rag(
    *,
    query: str,
    documents: Sequence[DocRecord],
    model_name: str = "gpt-4o-mini",
    top_k: int = 3,
    today_spend_usd: float = 0.0,
    daily_budget_usd: float = 5.0,
    allow_local_fallback: bool = True,
) -> RAGResult:
    """Execute grounded RAG pipeline with hallucination guard and FinOps budget enforcement."""
    started = time.perf_counter()
    request_id = f"req_{uuid.uuid4().hex[:12]}"
    lang = detect_language(query)
    booking_intent, suggested_service = detect_booking_intent(query)

    # FinOps Daily Budget Controller
    active_model = model_name
    fallback_triggered = False
    if model_name != "ollama-qwen2.5-local" and today_spend_usd >= daily_budget_usd:
        if allow_local_fallback:
            active_model = "ollama-qwen2.5-local"
            fallback_triggered = True
        else:
            raise BudgetExceededError(
                f"Daily AI USD budget (${daily_budget_usd:.4f}) exceeded "
                f"(current spend: ${today_spend_usd:.4f})."
            )

    chunks = retrieve_documents(query, documents, top_k=top_k)

    if not chunks:
        if lang == "ar":
            answer = (
                "عذراً، لا تتوفر معلومات موثّقة في قاعدة المعرفة المعتمدة للإجابة عن هذا السؤال بدقة. "
                "حرصاً على عدم تقديم معلومات غير دقيقة، يمكنك التواصل مباشرة مع فريق خدمة العملاء "
                "أو إعادة صياغة السؤال حول الخدمات، الأسعار، المواعيد، الشحن أو الحجوزات."
            )
        else:
            answer = (
                "I could not find verified evidence in the approved knowledge base to answer this question. "
                "To avoid unsupported claims, please contact our support team or ask about our clinic services, "
                "pricing, working hours, shipping/returns, or appointment booking."
            )
        grounded = False
        refusal_reason = "insufficient_kb_evidence"
        faithfulness_score = 1.0  # Faithful abstention
        citations: list[dict] = []
    else:
        citations = [
            {
                "doc_id": ch.doc_id,
                "citation_tag": f"[doc#{ch.doc_id}]",
                "title": ch.title,
                "category": ch.category,
                "score": ch.score,
                "excerpt": ch.excerpt,
            }
            for ch in chunks
        ]

        # Synthesize concise, strictly grounded reply with explicit [doc#id] citations
        top_chunks = chunks[:2]
        if lang == "ar":
            lines = ["بناءً على قاعدة المعرفة المعتمدة:"]
            for ch in top_chunks:
                lines.append(f"• {ch.excerpt} [doc#{ch.doc_id}]")
            if booking_intent:
                lines.append(
                    f"📅 رصد النظام رغبتك في حجز موعد ({suggested_service}). "
                    "يمكنك تأكيد الاسم، رقم الجوال، واليوم/الوقت المناسب لإتمام الحجز فوراً."
                )
            answer = "\n".join(lines)
        else:
            lines = ["Based on the verified knowledge base:"]
            for ch in top_chunks:
                lines.append(f"• {ch.excerpt} [doc#{ch.doc_id}]")
            if booking_intent:
                lines.append(
                    f"📅 Booking intent detected ({suggested_service}). "
                    "Share your name, phone number, preferred date and time to confirm immediately."
                )
            answer = "\n".join(lines)

        grounded = True
        refusal_reason = None
        # Faithfulness reflects grounded citation coverage + retrieval certainty
        top_score = chunks[0].score
        faithfulness_score = round(min(0.99, 0.78 + 0.21 * top_score), 3)

    context_text = "\n".join(c["excerpt"] for c in citations)
    system_prompt_tokens = 110
    prompt_tokens = system_prompt_tokens + estimate_tokens(query) + estimate_tokens(context_text)
    completion_tokens = estimate_tokens(answer)
    total_tokens = prompt_tokens + completion_tokens
    cost_usd = compute_cost_usd(active_model, prompt_tokens, completion_tokens)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 2)

    return RAGResult(
        request_id=request_id,
        query=query,
        language=lang,
        answer=answer,
        grounded=grounded,
        refusal_reason=refusal_reason,
        faithfulness_score=faithfulness_score,
        booking_intent=booking_intent,
        suggested_service=suggested_service,
        citations=citations,
        model_used=active_model,
        fallback_triggered=fallback_triggered,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        total_tokens=total_tokens,
        cost_usd=cost_usd,
        latency_ms=latency_ms,
    )
