from dataclasses import dataclass


@dataclass(frozen=True)
class GuardrailDecision:
    """Result of a guardrail check."""

    allowed: bool
    message: str
    category: str = "ok"


def allow() -> GuardrailDecision:
    return GuardrailDecision(allowed=True, message="", category="ok")


def block(category: str, message: str) -> GuardrailDecision:
    return GuardrailDecision(
        allowed=False,
        message=message,
        category=category,
    )
