"""Text embeddings from NVIDIA's free hosted Nemotron model.

Documents are embedded as passages and questions as queries. The two
modes share one vector space, and mixing them hurts retrieval.
"""

import json
from threading import Lock
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from config import settings

MODEL_NAME = settings.EMBEDDING_MODEL_NAME
_BATCH_SIZE = 16

_embeddings: "NvidiaEmbeddings | None" = None
_embeddings_lock = Lock()


class NvidiaEmbeddings:
    """OpenAI-compatible embeddings client for integrate.api.nvidia.com."""

    def __init__(self) -> None:
        api_key = settings.NVIDIA_API_KEY
        if not api_key:
            raise RuntimeError(
                "NVIDIA_API_KEY is required for embeddings. "
                "Create a free key at https://build.nvidia.com/settings."
            )

        self.model = settings.EMBEDDING_MODEL_NAME
        self.api_key = api_key
        self.endpoint = (
            f"{settings.NVIDIA_API_BASE.rstrip('/')}/embeddings"
        )

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._embed(texts, input_type="passage")

    def embed_query(self, text: str) -> list[float]:
        vectors = self._embed([text], input_type="query")
        return vectors[0]

    def _embed(
        self,
        texts: list[str],
        *,
        input_type: str,
    ) -> list[list[float]]:
        if not texts:
            return []

        vectors: list[list[float] | None] = [None] * len(texts)

        for start in range(0, len(texts), _BATCH_SIZE):
            batch = texts[start : start + _BATCH_SIZE]
            payload = self._post(
                {
                    "model": self.model,
                    "input": batch,
                    "input_type": input_type,
                    "encoding_format": "float",
                }
            )
            for item in payload["data"]:
                vectors[start + int(item["index"])] = item["embedding"]

        if any(vector is None for vector in vectors):
            raise RuntimeError(
                "NVIDIA embeddings response did not include every input."
            )

        return [vector for vector in vectors if vector is not None]

    def _post(self, body: dict) -> dict:
        request = Request(
            self.endpoint,
            data=json.dumps(body).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            method="POST",
        )

        try:
            with urlopen(request, timeout=60) as response:
                return json.load(response)
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:500]
            raise RuntimeError(
                f"NVIDIA embeddings request failed ({exc.code}): {detail}"
            ) from exc
        except URLError as exc:
            raise RuntimeError(
                f"Could not reach the NVIDIA embeddings API: {exc.reason}"
            ) from exc


def get_embeddings() -> NvidiaEmbeddings:
    """Create the NVIDIA embeddings client once and reuse it."""
    global _embeddings

    if _embeddings is not None:
        return _embeddings

    with _embeddings_lock:
        if _embeddings is not None:
            return _embeddings

        _embeddings = NvidiaEmbeddings()

    return _embeddings


class _LazyEmbeddingsProxy:
    """Backward-compatible proxy that defers client setup until first use."""

    def embed_query(self, text: str) -> list[float]:
        return get_embeddings().embed_query(text)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return get_embeddings().embed_documents(texts)

    def __getattr__(self, name: str) -> Any:
        return getattr(get_embeddings(), name)


embeddings = _LazyEmbeddingsProxy()
