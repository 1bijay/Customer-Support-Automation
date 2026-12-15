import hashlib
import json
import uuid
from pathlib import Path

from langchain_text_splitters import RecursiveCharacterTextSplitter
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    FilterSelector,
    MatchValue,
    PointStruct,
    VectorParams,
)

from config import settings
from rag.embeddings import get_embeddings
from rag.qdrant import COLLECTION_NAME, client

DOCUMENTS_DIR = settings.DOCUMENTS_DIR
MANIFEST_PATH = settings.MANIFEST_PATH
ALLOWED_EXTENSIONS = settings.ALLOWED_DOCUMENT_EXTENSIONS
VECTOR_SIZE = settings.EMBEDDING_VECTOR_SIZE

text_splitter = RecursiveCharacterTextSplitter(
    chunk_size=settings.CHUNK_SIZE,
    chunk_overlap=settings.CHUNK_OVERLAP,
    separators=[
        "\n\n",
        "\n",
        ". ",
        " ",
        "",
    ],
)


def _compute_file_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _load_manifest(manifest_path: Path = MANIFEST_PATH) -> dict[str, str]:
    if not manifest_path.exists():
        return {}

    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _save_manifest(
    manifest: dict[str, str],
    manifest_path: Path = MANIFEST_PATH,
) -> None:
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True),
        encoding="utf-8",
    )


def _iter_document_files(documents_dir: Path = DOCUMENTS_DIR) -> list[Path]:
    if not documents_dir.exists():
        return []

    return sorted(
        path
        for path in documents_dir.iterdir()
        if path.is_file() and path.suffix.lower() in ALLOWED_EXTENSIONS
    )


def _document_exists_in_qdrant(source: str) -> tuple[bool, str | None]:
    if not client.collection_exists(COLLECTION_NAME):
        return False, None

    points, _ = client.scroll(
        collection_name=COLLECTION_NAME,
        scroll_filter=Filter(
            must=[
                FieldCondition(
                    key="source",
                    match=MatchValue(value=source),
                )
            ]
        ),
        limit=1,
        with_payload=True,
        with_vectors=False,
    )

    if not points:
        return False, None

    payload = points[0].payload or {}
    return True, payload.get("file_hash")


def _delete_document_points(source: str) -> None:
    if not client.collection_exists(COLLECTION_NAME):
        return

    try:
        client.delete(
            collection_name=COLLECTION_NAME,
            points_selector=FilterSelector(
                filter=Filter(
                    must=[
                        FieldCondition(
                            key="source",
                            match=MatchValue(value=source),
                        )
                    ]
                )
            ),
        )
    except IndexError:
        # Local Qdrant storage can raise IndexError if its internal vector array
        # is out of sync; recreate the collection cleanly.
        client.delete_collection(collection_name=COLLECTION_NAME)
        create_collection()


def _collection_is_empty() -> bool:
    if not client.collection_exists(COLLECTION_NAME):
        return True
    return client.count(collection_name=COLLECTION_NAME).count == 0


def _existing_vector_size() -> int | None:
    info = client.get_collection(COLLECTION_NAME)
    vectors = info.config.params.vectors

    if hasattr(vectors, "size"):
        return int(vectors.size)

    if isinstance(vectors, dict) and vectors:
        first = next(iter(vectors.values()))
        size = getattr(first, "size", None)
        if size is None and isinstance(first, dict):
            size = first.get("size")
        if size is not None:
            return int(size)

    return None


def create_collection() -> bool:
    """Ensure the Qdrant collection matches the NVIDIA embedding size.

    Returns True when a collection is created or rebuilt. A rebuilt
    collection is empty, so callers must embed the documents again.
    """
    collections = client.get_collections().collections
    existing_names = [collection.name for collection in collections]

    if COLLECTION_NAME in existing_names:
        if _existing_vector_size() == VECTOR_SIZE:
            print(f"Collection already exists: {COLLECTION_NAME}")
            return False

        client.delete_collection(collection_name=COLLECTION_NAME)
        print(
            f"Rebuilt {COLLECTION_NAME} for {VECTOR_SIZE}-dimension embeddings."
        )

    client.create_collection(
        collection_name=COLLECTION_NAME,
        vectors_config=VectorParams(
            size=VECTOR_SIZE,
            distance=Distance.COSINE,
        ),
    )
    print(f"Created collection: {COLLECTION_NAME}")
    return True


def _chunk_file(file_path: Path) -> tuple[str, list[dict]]:
    text = file_path.read_text(encoding="utf-8")
    chunks = text_splitter.split_text(text)

    chunk_items = [
        {
            "text": chunk,
            "source": file_path.name,
            "chunk_index": index,
        }
        for index, chunk in enumerate(chunks)
    ]
    return text, chunk_items


def create_chunks(documents_dir: Path = DOCUMENTS_DIR) -> list[dict]:
    all_chunks = []

    for file_path in _iter_document_files(documents_dir):
        _, chunk_items = _chunk_file(file_path)
        print(f"\n{file_path.name}")
        print(f"Chunks created: {len(chunk_items)}")
        all_chunks.extend(chunk_items)

    return all_chunks


def index_document(
    file_path: Path,
    force: bool = False,
    manifest: dict[str, str] | None = None,
    manifest_path: Path = MANIFEST_PATH,
) -> dict:
    """Embed and upsert a single document only if it is new or modified."""
    source = file_path.name
    text, chunk_items = _chunk_file(file_path)

    if not chunk_items:
        return {
            "source": source,
            "status": "skipped",
            "reason": "empty_document",
            "chunks_indexed": 0,
        }

    file_hash = _compute_file_hash(text)
    local_manifest = (
        manifest if manifest is not None else _load_manifest(manifest_path)
    )

    if create_collection():
        local_manifest.clear()

    if _collection_is_empty() and local_manifest:
        local_manifest.clear()

    if not force:
        recorded_hash = local_manifest.get(source)
        if recorded_hash == file_hash:
            return {
                "source": source,
                "status": "skipped",
                "reason": "already_indexed",
                "chunks_indexed": 0,
            }

        if recorded_hash is None:
            exists_in_qdrant, qdrant_hash = _document_exists_in_qdrant(source)
            if exists_in_qdrant and qdrant_hash in (None, file_hash):
                local_manifest[source] = file_hash
                if manifest is None:
                    _save_manifest(local_manifest, manifest_path)
                return {
                    "source": source,
                    "status": "skipped",
                    "reason": "already_indexed",
                    "chunks_indexed": 0,
                }

    _delete_document_points(source)

    embeddings_model = get_embeddings()
    vectors = embeddings_model.embed_documents(
        [item["text"] for item in chunk_items]
    )

    points = [
        PointStruct(
            id=str(
                uuid.uuid5(
                    uuid.NAMESPACE_DNS,
                    f"{source}:{item['chunk_index']}",
                )
            ),
            vector=vector,
            payload={
                "text": item["text"],
                "source": source,
                "chunk_index": item["chunk_index"],
                "file_hash": file_hash,
            },
        )
        for item, vector in zip(chunk_items, vectors)
    ]

    client.upsert(
        collection_name=COLLECTION_NAME,
        points=points,
    )

    local_manifest[source] = file_hash
    if manifest is None:
        _save_manifest(local_manifest, manifest_path)

    print(f"Indexed {len(points)} chunks for {source}.")
    return {
        "source": source,
        "status": "indexed",
        "reason": "new_or_updated",
        "chunks_indexed": len(points),
    }


def index_uploaded_document(
    filename: str,
    content: bytes | str,
    force: bool = False,
    documents_dir: Path = DOCUMENTS_DIR,
    manifest_path: Path = MANIFEST_PATH,
) -> dict:
    """Save an uploaded document and embed it only if it is new or modified."""
    safe_name = Path(filename).name.strip()
    if not safe_name:
        raise ValueError("Filename must not be empty.")

    if Path(safe_name).suffix.lower() not in ALLOWED_EXTENSIONS:
        allowed = ", ".join(sorted(ALLOWED_EXTENSIONS))
        raise ValueError(f"Unsupported file type. Allowed types: {allowed}")

    if isinstance(content, bytes):
        try:
            text = content.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError("Uploaded file must be UTF-8 encoded text.") from exc
    else:
        text = content

    if not text.strip():
        raise ValueError("Uploaded document must not be empty.")

    documents_dir.mkdir(parents=True, exist_ok=True)
    target_path = documents_dir / safe_name
    target_path.write_text(text, encoding="utf-8")

    return index_document(
        target_path,
        force=force,
        manifest_path=manifest_path,
    )


def list_documents(
    documents_dir: Path = DOCUMENTS_DIR,
    manifest_path: Path = MANIFEST_PATH,
) -> list[dict]:
    manifest = _load_manifest(manifest_path)
    docs = []
    for file_path in _iter_document_files(documents_dir):
        text = file_path.read_text(encoding="utf-8")
        file_hash = _compute_file_hash(text)
        docs.append(
            {
                "filename": file_path.name,
                "size_bytes": file_path.stat().st_size,
                "indexed": manifest.get(file_path.name) == file_hash,
            }
        )
    return docs


def index_documents(
    force: bool = False,
    documents_dir: Path = DOCUMENTS_DIR,
    manifest_path: Path = MANIFEST_PATH,
) -> list[dict]:
    """Index only new or modified documents in the documents folder."""
    manifest = _load_manifest(manifest_path)
    if create_collection():
        manifest.clear()
    elif _collection_is_empty() and manifest:
        manifest.clear()

    results = []
    for file_path in _iter_document_files(documents_dir):
        result = index_document(
            file_path,
            force=force,
            manifest=manifest,
            manifest_path=manifest_path,
        )
        results.append(result)

    _save_manifest(manifest, manifest_path)

    indexed_count = sum(r["chunks_indexed"] for r in results)
    if indexed_count == 0:
        print("No new or updated documents to index.")

    return results


def delete_document(
    filename: str,
    delete_file: bool = True,
    documents_dir: Path = DOCUMENTS_DIR,
    manifest_path: Path = MANIFEST_PATH,
) -> dict:
    """Remove a document's embeddings from Qdrant, manifest, and optionally disk."""
    safe_name = Path(filename).name
    if not safe_name or safe_name in {".", ".."} or safe_name != filename:
        raise ValueError("Invalid document filename.")

    target_path = documents_dir / safe_name
    manifest = _load_manifest(manifest_path)
    existed_in_manifest = safe_name in manifest
    existed_on_disk = target_path.exists()

    if not existed_in_manifest and not existed_on_disk:
        raise FileNotFoundError(f"Document '{safe_name}' not found.")

    _delete_document_points(safe_name)

    if existed_in_manifest:
        manifest.pop(safe_name, None)
        _save_manifest(manifest, manifest_path)

    file_deleted = False
    if delete_file and existed_on_disk:
        target_path.unlink()
        file_deleted = True

    return {
        "filename": safe_name,
        "status": "deleted",
        "qdrant_deleted": True,
        "file_deleted": file_deleted,
    }


if __name__ == "__main__":
    create_collection()
    index_documents()
    print("\nIncremental document indexing completed.")
