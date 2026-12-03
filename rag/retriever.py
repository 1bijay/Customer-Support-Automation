from collections import OrderedDict
from threading import Lock

from config import settings
from rag.embeddings import get_embeddings
from rag.qdrant import COLLECTION_NAME, client

_QUERY_CACHE_MAX_SIZE = 128
_query_vector_cache: OrderedDict[tuple[int, str], list[float]] = OrderedDict()
_query_cache_lock = Lock()


def _embed_query(query: str) -> list[float]:
    model = get_embeddings()
    cache_key = (id(model), query)

    with _query_cache_lock:
        cached = _query_vector_cache.get(cache_key)
        if cached is not None:
            _query_vector_cache.move_to_end(cache_key)
            return cached

    vector = model.embed_query(query)

    with _query_cache_lock:
        _query_vector_cache[cache_key] = vector
        if len(_query_vector_cache) > _QUERY_CACHE_MAX_SIZE:
            _query_vector_cache.popitem(last=False)

    return vector


def search_knowledge_base(
    query: str,
    top_k: int = settings.RAG_TOP_K,
):
    if (
        not client.collection_exists(COLLECTION_NAME)
        or client.count(collection_name=COLLECTION_NAME).count == 0
    ):
        return []

    query_vector = _embed_query(query)

    results = client.query_points(
        collection_name=COLLECTION_NAME,
        query=query_vector,
        limit=top_k,
    ).points

    documents = []

    for result in results:
        payload = result.payload or {}
        documents.append(
            {
                "score": result.score,
                "source": payload.get("source"),
                "chunk_index": payload.get("chunk_index"),
                "text": payload.get("text"),
            }
        )

    return documents
