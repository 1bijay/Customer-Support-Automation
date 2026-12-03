from rag.index_documents import MANIFEST_PATH
from rag.qdrant import COLLECTION_NAME, client

if client.collection_exists(COLLECTION_NAME):
    client.delete_collection(collection_name=COLLECTION_NAME)
    print(f"Deleted collection: {COLLECTION_NAME}")
else:
    print("Collection does not exist.")

if MANIFEST_PATH.exists():
    MANIFEST_PATH.unlink()
    print(f"Removed manifest: {MANIFEST_PATH}")
