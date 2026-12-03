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


class ChatResponse(BaseModel):
    session_id: str
    response: str
