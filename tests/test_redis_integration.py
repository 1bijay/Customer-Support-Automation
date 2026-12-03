
import os
import uuid

import pytest
import redis


REDIS_URL = os.getenv(
    "REDIS_URL",
    "redis://localhost:6379/0",
)


@pytest.fixture(scope="module")
def redis_client():
    client = redis.Redis.from_url(
        REDIS_URL,
        decode_responses=True,
        socket_connect_timeout=3,
    )

    try:
        client.ping()
        yield client
    except redis.RedisError as exc:
        pytest.fail(f"Could not connect to Redis: {exc}")
    finally:
        client.close()


def test_redis_connection(redis_client):
    """Verify that Redis is reachable."""

    assert redis_client.ping() is True


def test_redis_can_store_and_retrieve_value(redis_client):
    """Verify that Redis can store and retrieve a test value."""

    key = f"pytest:integration:{uuid.uuid4().hex}"
    value = "customer-support-test"

    try:
        redis_client.set(key, value, ex=60)

        assert redis_client.get(key) == value
    finally:
        redis_client.delete(key)


def test_redis_can_store_json_string(redis_client):
    """Verify that Redis can store a serialized conversation-like value."""

    key = f"pytest:conversation:{uuid.uuid4().hex}"
    value = '{"role":"user","content":"Where is my order?"}'

    try:
        redis_client.set(key, value, ex=60)

        assert redis_client.get(key) == value
    finally:
        redis_client.delete(key)
