import json

from database.redis import redis_client


def save_message(
    session_id: str,
    role: str,
    content: str,
):
    key = f"chat:{session_id}"

    message = {
        "role": role,
        "content": content,
    }

    redis_client.rpush(
        key,
        json.dumps(message),
    )


def get_messages(
    session_id: str,
):
    key = f"chat:{session_id}"

    messages = redis_client.lrange(
        key,
        0,
        -1,
    )

    return [
        json.loads(message)
        for message in messages
    ]


def clear_memory(
    session_id: str,
):
    key = f"chat:{session_id}"

    redis_client.delete(key)