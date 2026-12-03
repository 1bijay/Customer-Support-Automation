from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from langchain_core.messages import HumanMessage
from qdrant_client.http.exceptions import ResponseHandlingException
from redis.exceptions import RedisError

from api.routes.documents import router as documents_router
from api.schemas.chat import ChatRequest, ChatResponse
from config import settings
from graph.workflow import app as support_app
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

# Register document endpoints (authentication disabled for now).
app.include_router(documents_router)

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
        return ChatResponse(
            session_id=session_id,
            response=decision.message,
        )

    if not allow_session(scoped_session_id):
        return ChatResponse(
            session_id=session_id,
            response=(
                "Too many messages. Please wait a minute and try again."
            ),
        )

    message = redact_sensitive(message)

    try:
        # 1. Load conversation history from Redis.
        history = load_chat_history(scoped_session_id)

        # 2. Save the incoming message.
        save_user_message(
            session_id=scoped_session_id,
            content=message,
        )

        # 3. Add the current message to the conversation.
        history.append(HumanMessage(content=message))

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

        # 6. Save the assistant response in Redis.
        save_assistant_message(
            session_id=scoped_session_id,
            content=response_text,
        )

        return ChatResponse(
            session_id=session_id,
            response=response_text,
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
