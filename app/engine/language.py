from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

SUPPORTED_LANGUAGES = ("en", "ne", "roman_ne")

_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
_LATIN_RE = re.compile(r"[A-Za-z]")
_NON_SUPPORTED_SCRIPT_RE = re.compile(
    r"[\u0600-\u06FF\u0400-\u04FF\u4E00-\u9FFF\u3040-\u30FF\uAC00-\uD7AF]"
)
_WORD_RE = re.compile(r"[A-Za-z]+")

_NEPALI_DEVANAGARI_HINTS = frozenset(
    {
        "नमस्ते",
        "धन्यवाद",
        "तपाईं",
        "तपाईंलाई",
        "कस्तो",
        "छ",
        "छु",
        "छैन",
        "हो",
        "हजुर",
        "मेरो",
        "मद्दत",
        "स्वागत",
        "कृपया",
        "फेरि",
        "भेटौंला",
    }
)

_HINDI_DEVANAGARI_HINTS = frozenset(
    {
        "क्या",
        "है",
        "हूँ",
        "मैं",
        "आप",
        "कैसे",
        "मेरा",
        "नहीं",
        "कृपया",
        "अच्छा",
        "ठीक",
        "कहाँ",
    }
)

DEFAULT_ROMAN_NEPALI_VOCAB = frozenset(
    {
        "namaste",
        "namaskar",
        "nmste",
        "dhanyabad",
        "dhanyabaad",
        "danyabad",
        "dhanyavad",
        "tapai",
        "tapailai",
        "kasto",
        "cha",
        "chha",
        "xa",
        "hajur",
        "mero",
        "maddat",
        "sahayog",
        "swagat",
        "bhetaula",
        "feri",
        "ho",
        "chaina",
        "xaina",
        "ramro",
        "sanchai",
        "khabar",
        "subha",
        "din",
        "rahos",
    }
)


@dataclass(frozen=True)
class LanguageResult:
    language: str
    confidence: float
    is_supported: bool
    is_mixed: bool = False


def load_bot_config(config_path: str | Path = "bot.yaml") -> dict[str, Any]:
    path = Path(config_path)
    if not path.exists():
        return {}
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def detect_language(
    text: str | None,
    *,
    config: dict[str, Any] | None = None,
    mixed_strategy: str | None = None,
    roman_vocab: frozenset[str] | None = None,
) -> LanguageResult:
    """Lightweight language detector for en, ne, and roman_ne without LLM calls."""
    if not text or not str(text).strip():
        return LanguageResult(language="en", confidence=0.0, is_supported=False)

    cleaned = str(text).strip()
    if _NON_SUPPORTED_SCRIPT_RE.search(cleaned):
        return LanguageResult(
            language="unsupported",
            confidence=0.95,
            is_supported=False,
        )

    cfg = config if config is not None else load_bot_config()
    policy = cfg.get("language_policy", {})
    strategy = mixed_strategy or policy.get("mixed_strategy", "prefer_nepali")

    vocab = set(roman_vocab or DEFAULT_ROMAN_NEPALI_VOCAB)
    for canonical, variants in (cfg.get("slang_glossary") or {}).items():
        if canonical in ("namaste", "dhanyabad"):
            vocab.add(canonical.lower())
            for v in variants or []:
                vocab.add(str(v).lower())

    has_devanagari = bool(_DEVANAGARI_RE.search(cleaned))
    has_latin = bool(_LATIN_RE.search(cleaned))

    if has_devanagari:
        tokens = set(cleaned.split())
        hindi_hits = len(tokens & _HINDI_DEVANAGARI_HINTS)
        nepali_hits = len(tokens & _NEPALI_DEVANAGARI_HINTS)
        if hindi_hits > nepali_hits:
            return LanguageResult(
                language="unsupported",
                confidence=0.85,
                is_supported=False,
            )

        if has_latin:
            if strategy == "prefer_english":
                return LanguageResult(
                    language="en",
                    confidence=0.8,
                    is_supported=True,
                    is_mixed=True,
                )
            return LanguageResult(
                language="ne",
                confidence=0.9,
                is_supported=True,
                is_mixed=True,
            )

        return LanguageResult(language="ne", confidence=0.98, is_supported=True)

    words = [w.lower() for w in _WORD_RE.findall(cleaned)]
    if not words:
        return LanguageResult(language="en", confidence=0.5, is_supported=True)

    roman_hits = sum(1 for w in words if w in vocab)
    if roman_hits > 0:
        ratio = roman_hits / len(words)
        is_mixed = roman_hits < len(words)
        if is_mixed and strategy == "prefer_english" and ratio < 0.5:
            return LanguageResult(
                language="en",
                confidence=round(1.0 - ratio, 2),
                is_supported=True,
                is_mixed=True,
            )
        return LanguageResult(
            language="roman_ne",
            confidence=round(min(0.98, 0.65 + 0.35 * ratio), 2),
            is_supported=True,
            is_mixed=is_mixed,
        )

    return LanguageResult(language="en", confidence=0.95, is_supported=True)
