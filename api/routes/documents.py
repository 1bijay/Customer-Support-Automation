from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from pydantic import BaseModel
from qdrant_client.http.exceptions import ResponseHandlingException

from config import settings
from guardrails.input_guard import screen_input
from guardrails.output_guard import screen_output
from guardrails.rate_limit import allow_session
from rag.index_documents import (
    delete_document,
    index_documents,
    index_uploaded_document,
    list_documents,
)

router = APIRouter(prefix="/api/v1/documents", tags=["Documents"])

MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB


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
    if not allow_session("documents-api"):
        raise HTTPException(status_code=429, detail="Too many document requests. Please wait a minute.")

    content = await file.read()
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="File too large. Maximum size is 5 MB.")
    filename_check = screen_input(file.filename or "document.txt")
    if not filename_check.allowed:
        raise HTTPException(status_code=400, detail=filename_check.message)

    try:
        return index_uploaded_document(
            filename=file.filename or "",
            content=content,
            force=force,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=screen_output(str(exc))) from exc
    except ResponseHandlingException as exc:
        print(f"Qdrant connection error during upload: {exc}")
        raise _qdrant_unavailable_error(exc) from exc
    except Exception as exc:
        print(f"Document upload error: {exc}")
        raise HTTPException(
            status_code=500,
            detail=screen_output(f"Document upload and indexing failed: {exc}"),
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
            detail=screen_output(f"Document sync failed: {exc}"),
        ) from exc


@router.delete("/{filename}")
def remove_document(
    filename: str,
    delete_file: bool = Query(default=True),
):
    """Delete a document's embeddings from Qdrant and optionally remove the file."""
    filename_check = screen_input(filename)
    if not filename_check.allowed:
        raise HTTPException(status_code=400, detail=filename_check.message)

    try:
        return delete_document(filename=filename, delete_file=delete_file)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=screen_output(str(exc))) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=screen_output(str(exc))) from exc
    except ResponseHandlingException as exc:
        print(f"Qdrant connection error during delete: {exc}")
        raise _qdrant_unavailable_error(exc) from exc
    except Exception as exc:
        print(f"Document delete error: {exc}")
        raise HTTPException(
            status_code=500,
            detail=screen_output(f"Document delete failed: {exc}"),
        ) from exc


class DocumentUpdateRequest(BaseModel):
    content: str


@router.get("/{filename}")
def get_document_content(filename: str):
    """Read a knowledge base document's text content for editing."""
    filename_check = screen_input(filename)
    if not filename_check.allowed:
        raise HTTPException(status_code=400, detail=filename_check.message)

    target_path = settings.DOCUMENTS_DIR / filename
    if not target_path.exists() or target_path.name != filename:
        raise HTTPException(status_code=404, detail=f"Document '{filename}' not found.")

    return {
        "filename": filename,
        "content": target_path.read_text(encoding="utf-8", errors="replace"),
    }


@router.put("/{filename}")
def update_document_content(filename: str, body: DocumentUpdateRequest):
    """Update a knowledge base document's content and re-index it in Qdrant."""
    filename_check = screen_input(filename)
    if not filename_check.allowed:
        raise HTTPException(status_code=400, detail=filename_check.message)

    try:
        return index_uploaded_document(
            filename=filename,
            content=body.content.encode("utf-8"),
            force=True,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=screen_output(str(exc))) from exc
    except ResponseHandlingException as exc:
        print(f"Qdrant connection error during update: {exc}")
        raise _qdrant_unavailable_error(exc) from exc
    except Exception as exc:
        print(f"Document update error: {exc}")
        raise HTTPException(
            status_code=500,
            detail=screen_output(f"Document update failed: {exc}"),
        ) from exc
