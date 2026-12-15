import re
from collections.abc import Mapping
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from config import settings

_SECRET_TOKEN = re.compile(r"\b(?:sk|gsk|pk)_[A-Za-z0-9]{8,}\b")
_JWT = re.compile(
    r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"
)
_CARD_CANDIDATE = re.compile(r"\b(?:\d[ -]?){13,19}\b")
_CARD_PIN = re.compile(
    r"\b(?:(?:card|atm|debit|credit)\s+)?pin(?:\s*(?:code|number))?"
    r"\s*(?:is|:|=)\s*\d{4,6}\b"
    r"|\b(?:cvv|cvc)\s*(?:code|number|is|:|=)?\s*\d{3,4}\b",
    re.IGNORECASE,
)
_CUSTOMER_ID_FIELD = re.compile(
    r"(?i)\bcustomer_id\b\s*[:=]\s*\d+"
)
_REFUND_CLAIM = re.compile(
    r"(?i)(?:\b(?:i have|i've|we have|we've)\s+"
    r"(?:approved|processed|issued|paid)\s+"
    r"(?:your\s+|the\s+|a\s+)?refund\b)"
    r"|(?:\byour refund (?:has been|was) "
    r"(?:approved|processed|issued|paid)\b)"
)

_HIDDEN_FIELDS = frozenset(
    {
        "customer_id",
        "password",
        "password_hash",
        "api_key",
        "pin",
        "card_pin",
        "pin_code",
        "atm_pin",
        "cvv",
        "cvc",
    }
)

_REFUND_REPLACEMENT = "I can't approve or pay a refund from this chat"


def redact_sensitive(text: str) -> str:
    """Remove secrets and payment card numbers from text shown or stored."""

    if not isinstance(text, str):
        text = str(text)

    cleaned = _SECRET_TOKEN.sub("[redacted-secret]", text)
    cleaned = _JWT.sub("[redacted-token]", cleaned)
    cleaned = _CARD_CANDIDATE.sub(_redact_card, cleaned)
    cleaned = _CARD_PIN.sub("[redacted-pin]", cleaned)
    cleaned = _hide_configured_secrets(cleaned)
    return cleaned


def screen_output(text: str) -> str:
    """Make an assistant or tool reply safe to show the customer.

    Refund policy text such as "processed within 5 to 7 business days"
    is left intact. Only first-person claims that a refund was approved
    or paid are rewritten, because this system never issues refunds.
    """

    cleaned = redact_sensitive(text)
    cleaned = _CUSTOMER_ID_FIELD.sub(
        "customer_id: [hidden]",
        cleaned,
    )
    cleaned = _REFUND_CLAIM.sub(_REFUND_REPLACEMENT, cleaned)

    base_dir = str(settings.BASE_DIR)
    if base_dir and base_dir in cleaned:
        cleaned = cleaned.replace(base_dir, "[internal-path]")

    return cleaned


def sanitize_payload(value: Any) -> Any:
    """Recursively redact secrets and drop internal identity fields."""

    if isinstance(value, str):
        return screen_output(value)

    if isinstance(value, Mapping):
        return {
            str(key): sanitize_payload(item)
            for key, item in value.items()
            if str(key) not in _HIDDEN_FIELDS
        }

    if isinstance(value, (list, tuple)):
        return [sanitize_payload(item) for item in value]

    return value


def json_ready(value: Any) -> Any:
    """Convert database values into JSON-safe MCP results."""

    if isinstance(value, Mapping):
        return {str(key): json_ready(item) for key, item in value.items()}

    if isinstance(value, (list, tuple)):
        return [json_ready(item) for item in value]

    if isinstance(value, datetime):
        return value.isoformat(sep=" ")

    if isinstance(value, date):
        return value.isoformat()

    if isinstance(value, Decimal):
        return float(value)

    return value


def _redact_card(match: re.Match[str]) -> str:
    digits = re.sub(r"\D", "", match.group(0))

    if 13 <= len(digits) <= 19 and _luhn_valid(digits):
        return "[redacted-card]"

    return match.group(0)


def _luhn_valid(digits: str) -> bool:
    total = 0
    reverse = digits[::-1]

    for index, char in enumerate(reverse):
        number = int(char)
        if index % 2 == 1:
            number *= 2
            if number > 9:
                number -= 9
        total += number

    return total % 10 == 0


def _hide_configured_secrets(text: str) -> str:
    secrets = (
        settings.GROQ_API_KEY,
        settings.NVIDIA_API_KEY,
        settings.MYSQL_PASSWORD,
    )

    for secret in secrets:
        if secret and len(secret) >= 8 and secret in text:
            text = text.replace(secret, "[redacted-secret]")

    return text
