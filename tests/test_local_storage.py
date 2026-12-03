from qdrant_client import QdrantClient

from database.redis import LocalRedisStore
from memory import chat_service, redis_memory
from rag import index_documents as indexer_module
from rag import retriever as retriever_module


class _StubEmbeddings:
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [[0.25] * indexer_module.VECTOR_SIZE for _ in texts]

    def embed_query(self, text: str) -> list[float]:
        return [0.25] * indexer_module.VECTOR_SIZE


def test_local_redis_store_persists_chat_history(tmp_path, monkeypatch):
    db_path = tmp_path / "chat_memory.db"
    store = LocalRedisStore(db_path=db_path)

    monkeypatch.setattr(redis_memory, "redis_client", store)

    session_id = "user:2:session:local-test"
    chat_service.save_user_message(session_id, "Where is my order?")
    chat_service.save_assistant_message(session_id, "Checking order status.")
    store.close()

    # Re-open from the same SQLite file to verify persistence across restarts.
    reopened_store = LocalRedisStore(db_path=db_path)
    monkeypatch.setattr(redis_memory, "redis_client", reopened_store)

    history = chat_service.load_chat_history(session_id)
    assert [msg.content for msg in history] == [
        "Where is my order?",
        "Checking order status.",
    ]

    redis_memory.clear_memory(session_id)
    assert chat_service.load_chat_history(session_id) == []
    reopened_store.close()


def test_local_qdrant_persists_and_retrieves_documents(tmp_path, monkeypatch):
    qdrant_dir = tmp_path / "qdrant_storage"
    docs_dir = tmp_path / "documents"
    manifest_path = tmp_path / "indexed_manifest.json"
    stub_embeddings = _StubEmbeddings()

    local_client = QdrantClient(path=str(qdrant_dir))
    monkeypatch.setattr(indexer_module, "client", local_client)
    monkeypatch.setattr(indexer_module, "get_embeddings", lambda: stub_embeddings)

    result = indexer_module.index_uploaded_document(
        filename="refund_test.txt",
        content="Refunds are accepted within 7 days of delivery.",
        documents_dir=docs_dir,
        manifest_path=manifest_path,
    )
    assert result["status"] == "indexed"
    assert result["chunks_indexed"] == 1
    local_client.close()

    # Re-open from disk to confirm vectors persist without Docker.
    reopened_client = QdrantClient(path=str(qdrant_dir))
    monkeypatch.setattr(retriever_module, "client", reopened_client)
    monkeypatch.setattr(retriever_module, "get_embeddings", lambda: stub_embeddings)
    retriever_module._query_vector_cache.clear()

    hits = retriever_module.search_knowledge_base("What is the refund window?")
    assert len(hits) == 1
    assert hits[0]["source"] == "refund_test.txt"
    assert "7 days" in hits[0]["text"]
    reopened_client.close()
