import os
import re

from config import settings
from guardrails.decision import GuardrailDecision, allow, block
from guardrails.input_guard import screen_input

_ORDER_ID = re.compile(r"^ORD\d{3,12}$")

_PRIORITIES = {
    "low": "Low",
    "medium": "Medium",
    "high": "High",
    "urgent": "Urgent",
}


def trusted_customer_id() -> int:
    """Customer bound to this MCP process. The model cannot choose it."""

    raw = os.getenv("MCP_CUSTOMER_ID", str(settings.DEFAULT_CUSTOMER_ID))

    try:
        value = int(raw)
    except (TypeError, ValueError):
        return settings.DEFAULT_CUSTOMER_ID

    if value < 1:
        return settings.DEFAULT_CUSTOMER_ID

    return value


def normalize_order_id(order_id: str | None) -> str | None:
    """Accept ORD1001, ORD-1001, and ORD 1001. Reject anything else."""

    if not isinstance(order_id, str):
        return None

    compact = re.sub(r"[\s-]", "", order_id.strip()).upper()

    if not _ORDER_ID.match(compact):
        return None

    return compact


def validate_customer_id(customer_id: int | None) -> GuardrailDecision:
    try:
        value = int(customer_id)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return block(
            "customer",
            "A valid customer account is required.",
        )

    if value < 1:
        return block(
            "customer",
            "A valid customer account is required.",
        )

    return allow()


def prepare_knowledge_query(query: str | None) -> tuple[GuardrailDecision, str]:
    text = "" if query is None else str(query).strip()

    if len(text) < 2:
        return (
            block(
                "knowledge",
                "Please provide a short question about company policy.",
            ),
            "",
        )

    if len(text) > 500:
        return (
            block(
                "knowledge",
                "That search is too long. Please ask a shorter question.",
            ),
            "",
        )

    decision = screen_input(text)
    if not decision.allowed:
        return decision, ""

    return allow(), text


def prepare_ticket(
    subject: str | None,
    description: str | None,
    priority: str | None,
) -> tuple[GuardrailDecision, dict]:
    subject_text = "" if subject is None else str(subject).strip()
    description_text = (
        "" if description is None else str(description).strip()
    )

    if not 3 <= len(subject_text) <= 120:
        return (
            block(
                "ticket",
                "Ticket subject must be between 3 and 120 characters.",
            ),
            {},
        )

    if not 5 <= len(description_text) <= 2000:
        return (
            block(
                "ticket",
                "Ticket description must be between 5 and 2000 characters.",
            ),
            {},
        )

    label = str(priority or "Medium").strip().lower()
    if label not in _PRIORITIES:
        return (
            block(
                "ticket",
                "Priority must be Low, Medium, High, or Urgent.",
            ),
            {},
        )

    for text in (subject_text, description_text):
        decision = screen_input(text)
        if not decision.allowed:
            return decision, {}

    return allow(), {
        "subject": subject_text,
        "description": description_text,
        "priority": _PRIORITIES[label],
    }
