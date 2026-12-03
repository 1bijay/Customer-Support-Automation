from memory.redis_memory import (
    save_message,
    get_messages,
)


session_id = "test-session-001"


save_message(
    session_id=session_id,
    role="user",
    content="What is your refund policy?",
)


save_message(
    session_id=session_id,
    role="assistant",
    content="Customers can request a refund within 7 days.",
)


messages = get_messages(
    session_id
)


for message in messages:

    print(
        f"{message['role']}: "
        f"{message['content']}"
    )