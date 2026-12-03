
import os

import pytest
from dotenv import load_dotenv
from qdrant_client import QdrantClient

load_dotenv()

QDRANT_URL = os.getenv("QDRANT_URL", "http://localhost:6333")
COLLECTION_NAME = os.getenv(
    "QDRANT_COLLECTION_NAME",
    "support_knowledge",
)


@pytest.fixture(scope="module")
def qdrant_client():
    client = QdrantClient(url=QDRANT_URL)

    try:
        client.get_collections()
        yield client
    except Exception as exc:
        pytest.fail(f"Could not connect to Qdrant: {exc}")
    finally:
        client.close()


def test_qdrant_connection(qdrant_client):
    collections = qdrant_client.get_collections()
    assert collections is not None


def test_documents_collection_exists(qdrant_client):
    collections = qdrant_client.get_collections()
    collection_names = [
        collection.name for collection in collections.collections
    ]

    assert COLLECTION_NAME in collection_names


def test_documents_collection_has_valid_configuration(qdrant_client):
    info = qdrant_client.get_collection(COLLECTION_NAME)

    assert info is not None
    assert info.config.params.vectors is not None
