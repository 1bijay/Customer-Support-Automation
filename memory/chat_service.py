from langchain_core.messages import (
    HumanMessage,
    AIMessage,
)

from memory.redis_memory import (
    get_messages,
    save_message,
)


def load_chat_history(
    session_id: str,
):
    history = get_messages(
        session_id
    )

    messages = []

    for message in history:

        if message["role"] == "user":

            messages.append(
                HumanMessage(
                    content=message["content"]
                )
            )

        elif message["role"] == "assistant":

            messages.append(
                AIMessage(
                    content=message["content"]
                )
            )

    return messages


def save_user_message(
    session_id: str,
    content: str,
):
    save_message(
        session_id=session_id,
        role="user",
        content=content,
    )


def save_assistant_message(
    session_id: str,
    content: str,
):
    save_message(
        session_id=session_id,
        role="assistant",
        content=content,
    )