import time
from collections import deque
from threading import Lock

WINDOW_SECONDS = 60
MAX_MESSAGES = 30

_buckets: dict[str, deque[float]] = {}
_lock = Lock()


def allow_session(session_id: str) -> bool:
    """Allow up to 30 messages per session in a rolling minute."""

    now = time.monotonic()

    with _lock:
        bucket = _buckets.setdefault(session_id, deque())

        while bucket and now - bucket[0] > WINDOW_SECONDS:
            bucket.popleft()

        if len(bucket) >= MAX_MESSAGES:
            return False

        bucket.append(now)
        return True


def reset_rate_limits() -> None:
    with _lock:
        _buckets.clear()
