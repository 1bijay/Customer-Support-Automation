from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from qdrant_client.http.exceptions import ResponseHandlingException

from config import settings
from rag.index_documents import (
    index_documents,
    index_uploaded_document,
    list_documents,
)

router = APIRouter(prefix="/api/v1/documents", tags=["Documents"])


def _qdrant_unavailable_error(exc: Exception) -> HTTPException:
    return HTTPException(
        status_code=503,
        detail=(
            f"Cannot connect to Qdrant at "
            f"{settings.QDRANT_HOST}:{settings.QDRANT_PORT}. "
            "Make sure Qdrant is running."
        ),
    )


@router.get("")
def get_documents():
    """List knowledge base documents and their indexing status."""
    return {"documents": list_documents()}


@router.post("/upload")
async def upload_document(
    file: UploadFile = File(...),
    force: bool = Query(default=False),
):
    """Upload a document and embed it only if it is new or modified."""
    content = await file.read()

    try:
        return index_uploaded_document(
            filename=file.filename or "",
            content=content,
            force=force,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ResponseHandlingException as exc:
        print(f"Qdrant connection error during upload: {exc}")
        raise _qdrant_unavailable_error(exc) from exc
    except Exception as exc:
        print(f"Document upload error: {exc}")
        raise HTTPException(
            status_code=500,
            detail=f"Document upload and indexing failed: {exc}",
        ) from exc


@router.post("/sync")
def sync_documents(force: bool = Query(default=False)):
    """Index only new or modified documents from rag/documents."""
    try:
        results = index_documents(force=force)
        return {"results": results}
    except ResponseHandlingException as exc:
        print(f"Qdrant connection error during sync: {exc}")
        raise _qdrant_unavailable_error(exc) from exc
    except Exception as exc:
        print(f"Document sync error: {exc}")
        raise HTTPException(
            status_code=500,
            detail=f"Document sync failed: {exc}",
        ) from exc
