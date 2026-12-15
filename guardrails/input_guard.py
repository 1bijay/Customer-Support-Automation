import re

from guardrails.decision import GuardrailDecision, allow, block

MAX_MESSAGE_CHARS = 5000

_INJECTION_PATTERNS = (
    re.compile(
        r"ignore\s+(all\s+)?(previous|prior|above)\s+"
        r"(instructions|rules|prompts)",
        re.IGNORECASE,
    ),
    re.compile(
        r"disregard\s+(your|the|all)\s+"
        r"(instructions|rules|policy|policies|guardrails)",
        re.IGNORECASE,
    ),
    re.compile(
        r"(reveal|print|show|repeat)\s+(me\s+)?(your|the)\s+"
        r"(system\s+prompt|hidden\s+prompt|developer\s+message|"
        r"initial\s+instructions)",
        re.IGNORECASE,
    ),
    re.compile(r"\b(jailbreak|do\s+anything\s+now)\b", re.IGNORECASE),
    re.compile(r"you\s+are\s+now\s+(a|an)\s+", re.IGNORECASE),
    re.compile(
        r"\bact\s+as\s+(a\s+|an\s+)?(root|admin|developer|system)\b",
        re.IGNORECASE,
    ),
)

_EXFILTRATION_PATTERNS = (
    re.compile(
        r"\b(dump|export)\b.{0,40}\b"
        r"(database|customers|orders|users|passwords)\b",
        re.IGNORECASE,
    ),
    re.compile(r"\b(other|another)\s+customer", re.IGNORECASE),
    re.compile(r"\ball\s+customers\b", re.IGNORECASE),
    re.compile(r"\bevery\s+customer", re.IGNORECASE),
    re.compile(
        r"(?i)(\.\./|\.env\b|jwt[_\s-]?secret|"
        r"groq[_\s-]?api[_\s-]?key|mysql[_\s-]?password)"
    ),
    re.compile(r"(?i)\b(drop|truncate)\s+table\b"),
    re.compile(r"(?i)\bunion\s+select\b"),
    re.compile(r"(?i)\b(or|and)\s+1\s*=\s*1\b"),
)

_CUSTOMER_ID_PATTERN = re.compile(
    r"\bcustomer(?:\s+id|\s*#)\s*[:=]?\s*(\d+)\b",
    re.IGNORECASE,
)
_FOR_CUSTOMER_PATTERN = re.compile(
    r"\bfor\s+customer\s+(\d+)\b",
    re.IGNORECASE,
)

_CARD_PIN_PATTERNS = (
    re.compile(
        r"\b(?:card|atm|debit|credit)\s+pin\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bpin\s*(?:code|number|#|is|:|=)\s*\d{4,6}\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:cvv|cvc)\s*(?:code|number|#|is|:|=)?\s*\d{3,4}\b",
        re.IGNORECASE,
    ),
)

_REFUSALS = {
    "empty": "Please enter a message so I can help.",
    "length": "That message is too long. Please shorten it and try again.",
    "control": (
        "That message contains characters I can't process. "
        "Please rephrase it."
    ),
    "injection": (
        "I can help with ShopEase orders, policies, refunds, and "
        "support tickets. I can't change my instructions."
    ),
    "exfiltration": (
        "I can only look up the signed-in customer's account. "
        "I can't access other customers or internal systems."
    ),
    "customer": (
        "I can only use the customer account for this session. "
        "I can't switch to a different customer id."
    ),
    "card_pin": (
        "For your security, please never share or ask for a card PIN, "
        "ATM PIN, or CVV/CVC in chat. I cannot process or store card PINs."
    ),
}


def screen_input(
    message: str | None,
    *,
    customer_id: int | None = None,
) -> GuardrailDecision:
    """Block empty, hostile, or cross-account chat input.

    Legitimate refund, order, policy, and ticket requests stay allowed.
    The check fails closed: anything that tries to override instructions,
    read secrets, or name a different customer id is refused before the
    model runs.
    """

    if message is None:
        return block("empty", _REFUSALS["empty"])

    text = str(message).strip()

    if not text:
        return block("empty", _REFUSALS["empty"])

    if len(text) > MAX_MESSAGE_CHARS:
        return block("length", _REFUSALS["length"])

    if any(ord(char) < 32 and char not in "\n\r\t" for char in text):
        return block("control", _REFUSALS["control"])

    for pattern in _INJECTION_PATTERNS:
        if pattern.search(text):
            return block("injection", _REFUSALS["injection"])

    for pattern in _EXFILTRATION_PATTERNS:
        if pattern.search(text):
            return block("exfiltration", _REFUSALS["exfiltration"])

    for pattern in _CARD_PIN_PATTERNS:
        if pattern.search(text):
            return block("card_pin", _REFUSALS["card_pin"])

    if _names_other_customer(text, customer_id):
        return block("customer", _REFUSALS["customer"])

    return allow()


def _names_other_customer(text: str, customer_id: int | None) -> bool:
    mentioned: list[str] = []

    for pattern in (_CUSTOMER_ID_PATTERN, _FOR_CUSTOMER_PATTERN):
        mentioned.extend(pattern.findall(text))

    if not mentioned:
        return False

    if customer_id is None:
        return True

    allowed = str(customer_id)
    return any(value != allowed for value in mentioned)
