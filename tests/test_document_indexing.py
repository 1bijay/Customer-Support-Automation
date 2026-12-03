import importlib
from types import SimpleNamespace

from fastapi.testclient import TestClient

from api.main import app
from rag import embeddings as embeddings_module
from rag import index_documents as indexer_module


class _FakeEmbeddings:
    def __init__(self):
        self.embed_documents_calls = []
        self.embed_query_calls = []

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        self.embed_documents_calls.append(list(texts))
        return [[0.1] * indexer_module.VECTOR_SIZE for _ in texts]

    def embed_query(self, text: str) -> list[float]:
        self.embed_query_calls.append(text)
        return [0.1] * indexer_module.VECTOR_SIZE


class _FakeQdrantClient:
    def __init__(self, collection_exists: bool = True):
        self.exists = collection_exists
        self.points: dict[str, dict] = {}
        self.deleted_sources: list[str] = []
        self.upserted_batches: list[list] = []

    def get_collections(self):
        collections = (
            [SimpleNamespace(name=indexer_module.COLLECTION_NAME)]
            if self.exists
            else []
        )
        return SimpleNamespace(collections=collections)

    def collection_exists(self, collection_name: str) -> bool:
        return self.exists

    def create_collection(self, collection_name: str, vectors_config):
        self.exists = True

    def get_collection(self, collection_name: str):
        return SimpleNamespace(
            config=SimpleNamespace(
                params=SimpleNamespace(
                    vectors=SimpleNamespace(size=indexer_module.VECTOR_SIZE)
                )
            )
        )

    def delete_collection(self, collection_name: str):
        self.exists = False
        self.points.clear()

    def count(self, collection_name: str):
        return SimpleNamespace(count=len(self.points))

    def scroll(self, collection_name: str, scroll_filter, limit: int, with_payload: bool, with_vectors: bool):
        target_source = scroll_filter.must[0].match.value
        matches = [
            SimpleNamespace(id=pid, payload=pdata["payload"])
            for pid, pdata in self.points.items()
            if pdata["payload"].get("source") == target_source
        ]
        return matches[:limit], None

    def delete(self, collection_name: str, points_selector):
        target_source = points_selector.filter.must[0].match.value
        self.deleted_sources.append(target_source)
        to_delete = [
            pid
            for pid, pdata in self.points.items()
            if pdata["payload"].get("source") == target_source
        ]
        for pid in to_delete:
            del self.points[pid]

    def upsert(self, collection_name: str, points: list):
        self.upserted_batches.append(points)
        for point in points:
            self.points[point.id] = {
                "vector": point.vector,
                "payload": point.payload,
            }


def test_import_does_not_load_embedding_model():
    import config

    reloaded = importlib.reload(embeddings_module)
    assert reloaded._embeddings is None
    assert reloaded.MODEL_NAME == config.settings.EMBEDDING_MODEL_NAME
    assert indexer_module.VECTOR_SIZE == config.settings.EMBEDDING_VECTOR_SIZE
    assert config.get_settings() is config.settings

    custom = config.Settings(API_URL="http://127.0.0.1:9000/")
    assert custom.API_URL == "http://127.0.0.1:9000"


def test_get_embeddings_caches_nvidia_client(monkeypatch):
    monkeypatch.setattr(embeddings_module, "_embeddings", None)
    init_calls = []

    class _StubNvidia:
        def __init__(self):
            init_calls.append(True)

    monkeypatch.setattr(embeddings_module, "NvidiaEmbeddings", _StubNvidia)

    first = embeddings_module.get_embeddings()
    second = embeddings_module.get_embeddings()

    assert first is second
    assert len(init_calls) == 1


def test_upload_embeds_only_new_or_modified_documents(tmp_path, monkeypatch):
    docs_dir = tmp_path / "documents"
    manifest_path = tmp_path / "indexed_manifest.json"
    fake_qdrant = _FakeQdrantClient(collection_exists=True)
    fake_embeddings = _FakeEmbeddings()

    monkeypatch.setattr(indexer_module, "client", fake_qdrant)
    monkeypatch.setattr(indexer_module, "get_embeddings", lambda: fake_embeddings)

    # First upload: new document -> embeds once.
    first_result = indexer_module.index_uploaded_document(
        filename="warranty.txt",
        content="Products include a 1-year limited warranty.",
        documents_dir=docs_dir,
        manifest_path=manifest_path,
    )
    assert first_result["status"] == "indexed"
    assert first_result["chunks_indexed"] == 1
    assert len(fake_embeddings.embed_documents_calls) == 1

    # Second upload with identical content -> skipped, embedding model not called again.
    second_result = indexer_module.index_uploaded_document(
        filename="warranty.txt",
        content="Products include a 1-year limited warranty.",
        documents_dir=docs_dir,
        manifest_path=manifest_path,
    )
    assert second_result["status"] == "skipped"
    assert second_result["reason"] == "already_indexed"
    assert second_result["chunks_indexed"] == 0
    assert len(fake_embeddings.embed_documents_calls) == 1

    # Modified upload -> deletes old points and re-embeds only the updated document.
    third_result = indexer_module.index_uploaded_document(
        filename="warranty.txt",
        content="Products include a 2-year extended warranty.",
        documents_dir=docs_dir,
        manifest_path=manifest_path,
    )
    assert third_result["status"] == "indexed"
    assert third_result["chunks_indexed"] == 1
    assert "warranty.txt" in fake_qdrant.deleted_sources
    assert len(fake_embeddings.embed_documents_calls) == 2


def test_index_documents_skips_all_when_unchanged(tmp_path, monkeypatch):
    docs_dir = tmp_path / "documents"
    docs_dir.mkdir(parents=True)
    (docs_dir / "faq.txt").write_text("Orders ship within 24 hours.", encoding="utf-8")
    manifest_path = tmp_path / "indexed_manifest.json"

    fake_qdrant = _FakeQdrantClient(collection_exists=True)
    fake_embeddings = _FakeEmbeddings()
    monkeypatch.setattr(indexer_module, "client", fake_qdrant)
    monkeypatch.setattr(indexer_module, "get_embeddings", lambda: fake_embeddings)

    first_run = indexer_module.index_documents(
        documents_dir=docs_dir,
        manifest_path=manifest_path,
    )
    assert [item["status"] for item in first_run] == ["indexed"]
    assert len(fake_embeddings.embed_documents_calls) == 1

    # Re-running index_documents with no new/changed files should not embed anything.
    second_run = indexer_module.index_documents(
        documents_dir=docs_dir,
        manifest_path=manifest_path,
    )
    assert [item["status"] for item in second_run] == ["skipped"]
    assert len(fake_embeddings.embed_documents_calls) == 1


def test_document_upload_list_and_sync_endpoints_without_auth(monkeypatch):
    from api.routes import documents as documents_route

    monkeypatch.setattr(
        documents_route,
        "index_uploaded_document",
        lambda filename, content, force=False: {
            "source": filename,
            "status": "indexed",
            "reason": "new_or_updated",
            "chunks_indexed": 2,
        },
    )
    monkeypatch.setattr(
        documents_route,
        "list_documents",
        lambda: [{"filename": "policy.txt", "size_bytes": 120, "indexed": True}],
    )
    monkeypatch.setattr(
        documents_route,
        "index_documents",
        lambda force=False: [
            {
                "source": "policy.txt",
                "status": "skipped",
                "reason": "already_indexed",
                "chunks_indexed": 0,
            }
        ],
    )

    client = TestClient(app)

    upload_resp = client.post(
        "/api/v1/documents/upload",
        files={"file": ("policy.txt", b"Policy details", "text/plain")},
    )
    assert upload_resp.status_code == 200
    assert upload_resp.json()["status"] == "indexed"
    assert upload_resp.json()["chunks_indexed"] == 2

    list_resp = client.get("/api/v1/documents")
    assert list_resp.status_code == 200
    assert list_resp.json() == {
        "documents": [{"filename": "policy.txt", "size_bytes": 120, "indexed": True}]
    }

    sync_resp = client.post("/api/v1/documents/sync")
    assert sync_resp.status_code == 200
    assert sync_resp.json()["results"][0]["status"] == "skipped"


def test_retriever_uses_lazy_embeddings_and_caches_repeated_queries(monkeypatch):
    from rag import retriever as retriever_module

    fake_embeddings = _FakeEmbeddings()
    monkeypatch.setattr(retriever_module, "get_embeddings", lambda: fake_embeddings)
    retriever_module._query_vector_cache.clear()

    class _FakeSearchClient:
        def collection_exists(self, collection_name):
            return True

        def count(self, collection_name):
            return SimpleNamespace(count=1)

        def query_points(self, collection_name, query, limit):
            return SimpleNamespace(
                points=[
                    SimpleNamespace(
                        score=0.95,
                        payload={
                            "source": "refund_policy.txt",
                            "chunk_index": 0,
                            "text": "Refunds within 7 days.",
                        },
                    )
                ]
            )

    monkeypatch.setattr(retriever_module, "client", _FakeSearchClient())

    first = retriever_module.search_knowledge_base("What is the refund policy?")
    second = retriever_module.search_knowledge_base("What is the refund policy?")

    assert len(first) == 1
    assert first == second
    assert len(fake_embeddings.embed_query_calls) == 1


def test_retriever_skips_embedding_when_qdrant_is_empty(monkeypatch):
    from rag import retriever as retriever_module

    def _fail_if_called():
        raise AssertionError("Embedding model should not be loaded when Qdrant is empty")

    monkeypatch.setattr(retriever_module, "get_embeddings", _fail_if_called)

    class _EmptyClient:
        def collection_exists(self, collection_name):
            return True

        def count(self, collection_name):
            return SimpleNamespace(count=0)

    monkeypatch.setattr(retriever_module, "client", _EmptyClient())
    assert retriever_module.search_knowledge_base("Any question") == []
