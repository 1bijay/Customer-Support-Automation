import atexit
from pathlib import Path
from threading import Lock
from typing import Any

from qdrant_client import QdrantClient

from config import settings

_client: QdrantClient | None = None
_client_lock = Lock()


def create_qdrant_client() -> QdrantClient:
    """Create a Qdrant client using embedded local storage by default (no Docker needed)."""
    if settings.QDRANT_MODE == "server":
        return QdrantClient(
            host=settings.QDRANT_HOST,
            port=settings.QDRANT_PORT,
        )

    storage_path = Path(settings.QDRANT_PATH)
    storage_path.mkdir(parents=True, exist_ok=True)
    return QdrantClient(path=str(storage_path))


def get_qdrant_client() -> QdrantClient:
    """Lazily initialize and cache the Qdrant client on first use."""
    global _client

    if _client is not None:
        return _client

    with _client_lock:
        if _client is None:
            _client = create_qdrant_client()

    return _client


def close_qdrant_client() -> None:
    """Close the cached Qdrant client cleanly so local storage locks are released."""
    global _client

    with _client_lock:
        if _client is not None:
            try:
                _client.close()
            finally:
                _client = None


atexit.register(close_qdrant_client)


class _LazyQdrantClientProxy:
    """Proxy that defers opening Qdrant storage until a method is actually called."""

    def __getattr__(self, name: str) -> Any:
        return getattr(get_qdrant_client(), name)


client: Any = _LazyQdrantClientProxy()

COLLECTION_NAME = settings.QDRANT_COLLECTION_NAME
