import json
import re
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from langchain_core.messages import HumanMessage
from qdrant_client.http.exceptions import ResponseHandlingException
from redis.exceptions import RedisError

from api.routes.customer import router as customer_router
from api.routes.documents import router as documents_router
from api.schemas.chat import ChatRequest, ChatResponse, EscalateRequest
from app.engine.fastpath import match_fastpath
from app.engine.language import detect_language
from config import settings
from database.mysql import get_connection
from graph.workflow import app as support_app
from guardrails.audit import get_audit_events, record_audit_event
from guardrails.input_guard import screen_input
from guardrails.output_guard import redact_sensitive, screen_output
from guardrails.rate_limit import allow_session
from memory.chat_service import (
    load_chat_history,
    save_assistant_message,
    save_user_message,
)
from rag.qdrant import close_qdrant_client


@asynccontextmanager
async def lifespan(_app: FastAPI):
    yield
    close_qdrant_client()


app = FastAPI(
    title="Enterprise Customer Support Automation",
    description=(
        "AI-powered customer support using "
        "LangGraph, RAG, Qdrant, and Redis"
    ),
    version="1.0.0",
    lifespan=lifespan,
)

# Register document and customer endpoints (authentication disabled for now).
app.include_router(documents_router)
app.include_router(customer_router)

if settings.FRONTEND_DIR.exists():
    app.mount(
        "/static",
        StaticFiles(directory=str(settings.FRONTEND_DIR)),
        name="static",
    )


@app.get("/", include_in_schema=False)
def serve_ui():
    """Serve the Bootstrap UI."""
    return FileResponse(settings.FRONTEND_DIR / "index.html")


@app.get("/health")
def health_check():
    """Check whether the API is running."""
    return {"status": "healthy"}


@app.post("/api/v1/chat", response_model=ChatResponse)
def chat(request: ChatRequest):
    """Process a chat request."""
    start_time = time.perf_counter()

    session_id = request.session_id.strip()
    message = request.message.strip()

    if not session_id or not message:
        raise HTTPException(
            status_code=422,
            detail="Session ID and message must not be empty.",
        )

    user_id = request.customer_id
    scoped_session_id = f"user:{user_id}:session:{session_id}"

    decision = screen_input(message, customer_id=user_id)
    if not decision.allowed:
        record_audit_event(
            "input_blocked",
            decision.category,
            decision.message,
            session_id=session_id,
            customer_id=user_id,
        )
        return ChatResponse(
            session_id=session_id,
            response=decision.message,
        )

    if not allow_session(scoped_session_id):
        record_audit_event(
            "rate_limit",
            "rate_limit",
            "Session rate limit exceeded",
            session_id=session_id,
            customer_id=user_id,
        )
        return ChatResponse(
            session_id=session_id,
            response=(
                "Too many messages. Please wait a minute and try again."
            ),
        )

    message = redact_sensitive(message)

    lang_result = detect_language(message)
    fp = match_fastpath(message, lang_result=lang_result)
    if fp.matched:
        elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
        return ChatResponse(
            session_id=session_id,
            response=fp.reply,
            detected_language=fp.detected_language,
            intent=fp.intent,
            fast_path=True,
            processing_time_ms=elapsed_ms,
        )

    lang = (request.language or "en").strip().lower()
    workflow_message = (
        message
        if lang == "en"
        else f"[Respond in language: {lang}] {message}"
    )

    try:
        # 1. Load conversation history from Redis.
        history = load_chat_history(scoped_session_id)

        # 2. Save the incoming message.
        save_user_message(
            session_id=scoped_session_id,
            content=message,
        )

        # 3. Add the current message to the conversation.
        history.append(HumanMessage(content=workflow_message))

        # 4. Run the existing LangGraph workflow.
        result = support_app.invoke(
            {
                "messages": history,
                "intent": "",
                "next_agent": "",
                "customer_id": user_id,
            }
        )

        # 5. Extract the assistant's final response.
        messages = result.get("messages", [])

        if not messages:
            raise RuntimeError(
                "The support workflow returned no messages."
            )

        response_text = messages[-1].content

        if not isinstance(response_text, str):
            response_text = str(response_text)

        response_text = screen_output(response_text)
        sources = _extract_sources(messages)

        # 6. Save the assistant response in Redis.
        save_assistant_message(
            session_id=scoped_session_id,
            content=response_text,
        )

        elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
        return ChatResponse(
            session_id=session_id,
            response=response_text,
            sources=sources,
            detected_language=lang_result.language,
            intent=fp.intent,
            fast_path=False,
            processing_time_ms=elapsed_ms,
        )

    except HTTPException:
        raise

    except RedisError as exc:
        print(f"Redis connection error: {exc}")
        raise HTTPException(
            status_code=503,
            detail=(
                f"Cannot connect to Redis at "
                f"{settings.REDIS_HOST}:{settings.REDIS_PORT}. "
                "Make sure Redis is running."
            ),
        ) from exc

    except ResponseHandlingException as exc:
        print(f"Qdrant connection error: {exc}")
        raise HTTPException(
            status_code=503,
            detail=(
                f"Cannot connect to Qdrant at "
                f"{settings.QDRANT_HOST}:{settings.QDRANT_PORT}. "
                "Make sure Qdrant is running."
            ),
        ) from exc

    except Exception as exc:
        # Keep internal exception details out of the API response.
        print(f"Chat API error: {exc}")

        raise HTTPException(
            status_code=500,
            detail="The support request could not be processed.",
        ) from exc


_SOURCE_PATTERN = re.compile(r"\[source:\s*([^\]]+)\]", re.IGNORECASE)


def _extract_sources(messages: list) -> list[str]:
    """Extract unique RAG document source names from workflow messages."""
    found: list[str] = []
    for msg in messages:
        content = getattr(msg, "content", "")
        if not isinstance(content, str):
            continue
        for match in _SOURCE_PATTERN.findall(content):
            name = match.strip()
            if name and name not in found:
                found.append(name)
    return found


@app.post("/api/v1/chat/stream")
def chat_stream(request: ChatRequest):
    """Stream a chat response as Server-Sent Events (SSE)."""
    result = chat(request)

    def _event_generator():
        words = result.response.split(" ")
        for idx, word in enumerate(words):
            chunk = word if idx == 0 else f" {word}"
            yield f"data: {json.dumps({'chunk': chunk})}\n\n"
        yield (
            f"data: {json.dumps({'done': True, 'sources': result.sources})}\n\n"
        )

    return StreamingResponse(_event_generator(), media_type="text/event-stream")


@app.post("/api/v1/chat/escalate")
def escalate_to_human(request: EscalateRequest):
    """Escalate the current chat session to a human agent by creating a high-priority ticket."""
    if not allow_session(f"escalate:{request.customer_id}"):
        raise HTTPException(status_code=429, detail="Too many escalation requests. Please wait a minute.")

    reason = redact_sensitive(request.reason.strip())
    summary = f"[Human Escalation - Session {request.session_id[:8]}] {reason}"
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO support_tickets (customer_id, issue_summary, priority, status) "
            "VALUES (%s, %s, %s, %s)",
            (request.customer_id, summary[:255], "high", "open"),
        )
        conn.commit()
        ticket_id = cursor.lastrowid
        cursor.close()
        conn.close()
        return {
            "status": "escalated",
            "ticket_id": ticket_id,
            "message": f"Escalated to a human agent (Ticket #{ticket_id}).",
        }
    except Exception as exc:
        print(f"Escalation error: {exc}")
        raise HTTPException(
            status_code=500,
            detail="Could not escalate to human agent.",
        ) from exc


@app.get("/api/v1/guardrails/audit")
def guardrails_audit(limit: int = 50):
    """Return recent guardrail block and rate-limit audit events."""
    return {"events": get_audit_events(limit=limit)}
