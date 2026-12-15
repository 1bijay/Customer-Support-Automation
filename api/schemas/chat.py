from pydantic import BaseModel, Field

from config import settings


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=5000)
    session_id: str = Field(
        default="api-test-session",
        min_length=1,
        max_length=100,
    )
    customer_id: int = Field(default=settings.DEFAULT_CUSTOMER_ID, ge=1)
    language: str = Field(default="en", min_length=2, max_length=20)


class ChatResponse(BaseModel):
    session_id: str
    response: str
    sources: list[str] = Field(default_factory=list)
    detected_language: str = "en"
    intent: str = "general_query"
    fast_path: bool = False
    processing_time_ms: float = 0.0


class EscalateRequest(BaseModel):
    session_id: str = Field(default="api-test-session", min_length=1, max_length=100)
    customer_id: int = Field(default=settings.DEFAULT_CUSTOMER_ID, ge=1)
    reason: str = Field(default="Customer requested human agent", min_length=1, max_length=1000)
