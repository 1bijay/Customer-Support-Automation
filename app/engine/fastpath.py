from __future__ import annotations

import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Any

from app.engine.language import LanguageResult, detect_language, load_bot_config

_PUNCT_RE = re.compile(r"[^\w\s\u0900-\u097F]+", re.UNICODE)
_SPACE_RE = re.compile(r"\s+")

_INTENT_PHRASES: dict[str, tuple[str, ...]] = {
    "greeting": (
        "hello",
        "hi",
        "hey",
        "good morning",
        "good afternoon",
        "good evening",
        "namaste",
        "namaskar",
        "नमस्ते",
        "नमस्कार",
    ),
    "thanks": (
        "thanks",
        "thank you",
        "thank u",
        "dhanyabad",
        "dhanyabaad",
        "धन्यवाद",
    ),
    "goodbye": (
        "bye",
        "goodbye",
        "see you",
        "take care",
        "good night",
        "फेरि भेटौंला",
    ),
}

_BUSINESS_KEYWORDS = frozenset(
    {
        "order",
        "refund",
        "cancel",
        "cancellation",
        "delivery",
        "shipping",
        "ticket",
        "policy",
        "warranty",
        "price",
        "track",
        "status",
        "broken",
        "damaged",
        "return",
        "help",
        "issue",
        "problem",
        "account",
    }
)


@dataclass(frozen=True)
class FastPathResult:
    matched: bool
    intent: str
    detected_language: str
    confidence: float
    reply: str = ""


def normalize_message(
    text: str,
    slang_glossary: dict[str, list[str]] | None = None,
) -> str:
    cleaned = _PUNCT_RE.sub(" ", text.strip().lower())
    cleaned = _SPACE_RE.sub(" ", cleaned).strip()
    if not cleaned:
        return ""

    slang_map: dict[str, str] = {}
    for canonical, variants in (slang_glossary or {}).items():
        canon = str(canonical).strip().lower()
        for variant in variants or []:
            slang_map[str(variant).strip().lower()] = canon

    tokens = [slang_map.get(tok, tok) for tok in cleaned.split(" ")]
    return " ".join(tokens)


def match_fastpath(
    message: str | None,
    *,
    bot_name: str | None = None,
    config: dict[str, Any] | None = None,
    fuzzy_threshold: float | None = None,
    lang_result: LanguageResult | None = None,
) -> FastPathResult:
    """Detect greeting/thanks/goodbye fast-path intents with zero LLM/DB calls."""
    cfg = config if config is not None else load_bot_config()
    detected = lang_result or detect_language(message, config=cfg)

    if not message or not str(message).strip():
        return FastPathResult(
            matched=False,
            intent="empty",
            detected_language=detected.language,
            confidence=0.0,
        )

    if not detected.is_supported:
        return FastPathResult(
            matched=False,
            intent="unsupported_language",
            detected_language=detected.language,
            confidence=detected.confidence,
        )

    normalized = normalize_message(str(message), cfg.get("slang_glossary"))
    if not normalized:
        return FastPathResult(
            matched=False,
            intent="empty",
            detected_language=detected.language,
            confidence=0.0,
        )

    words = normalized.split(" ")
    if len(words) > 5 or any(w in _BUSINESS_KEYWORDS for w in words):
        return FastPathResult(
            matched=False,
            intent="general_query",
            detected_language=detected.language,
            confidence=0.0,
        )

    threshold = (
        fuzzy_threshold
        if fuzzy_threshold is not None
        else float(cfg.get("language_policy", {}).get("fuzzy_threshold", 0.84))
    )

    best_intent = ""
    best_score = 0.0

    for intent, phrases in _INTENT_PHRASES.items():
        for phrase in phrases:
            if normalized == phrase:
                best_intent = intent
                best_score = 1.0
                break
            score = SequenceMatcher(None, normalized, phrase).ratio()
            if score >= threshold and score > best_score:
                best_intent = intent
                best_score = score
        if best_score == 1.0:
            break

    if not best_intent:
        return FastPathResult(
            matched=False,
            intent="general_query",
            detected_language=detected.language,
            confidence=0.0,
        )

    active_bot = bot_name or cfg.get("default_bot", "shopease")
    bot_cfg = (cfg.get("bots") or {}).get(active_bot, {})
    replies = (bot_cfg.get("fast_replies") or {}).get(best_intent, {})
    reply = replies.get(detected.language) or replies.get("en", "")

    return FastPathResult(
        matched=True,
        intent=best_intent,
        detected_language=detected.language,
        confidence=round(best_score, 2),
        reply=reply,
    )
