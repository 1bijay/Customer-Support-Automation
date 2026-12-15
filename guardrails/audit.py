from collections import deque
from datetime import datetime, timezone
from threading import Lock

_MAX_AUDIT_EVENTS = 100
_events: deque[dict] = deque(maxlen=_MAX_AUDIT_EVENTS)
_lock = Lock()


def record_audit_event(
    event_type: str,
    category: str,
    detail: str,
    *,
    session_id: str | None = None,
    customer_id: int | None = None,
) -> None:
    """Record a guardrail block or redaction event in memory."""
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "event_type": event_type,
        "category": category,
        "detail": detail,
        "session_id": session_id,
        "customer_id": customer_id,
    }
    with _lock:
        _events.appendleft(entry)


def get_audit_events(limit: int = 50) -> list[dict]:
    """Return recent guardrail audit events."""
    with _lock:
        return list(_events)[: max(1, limit)]
