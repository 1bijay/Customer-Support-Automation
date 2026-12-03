import sqlite3
from pathlib import Path
from threading import Lock

import redis

from config import settings


class LocalRedisStore:
    """Persistent SQLite-backed drop-in replacement for Redis list/kv operations."""

    def __init__(self, db_path: Path | str = settings.REDIS_LOCAL_DB_PATH):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = Lock()
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._init_schema()

    def _init_schema(self) -> None:
        with self._lock:
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS redis_lists (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    key TEXT NOT NULL,
                    value TEXT NOT NULL
                )
                """
            )
            self._conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_redis_lists_key ON redis_lists (key, id)"
            )
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS redis_kv (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                )
                """
            )
            self._conn.commit()

    def ping(self) -> bool:
        return True

    def rpush(self, key: str, *values: str) -> int:
        with self._lock:
            self._conn.executemany(
                "INSERT INTO redis_lists (key, value) VALUES (?, ?)",
                [(key, str(v)) for v in values],
            )
            self._conn.commit()
            row = self._conn.execute(
                "SELECT COUNT(*) FROM redis_lists WHERE key = ?",
                (key,),
            ).fetchone()
            return int(row[0]) if row else 0

    def lrange(self, key: str, start: int, end: int) -> list[str]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT value FROM redis_lists WHERE key = ? ORDER BY id ASC",
                (key,),
            ).fetchall()

        items = [row[0] for row in rows]
        length = len(items)
        if length == 0:
            return []

        if start < 0:
            start = max(length + start, 0)
        if end < 0:
            end = length + end

        if start > end or start >= length or end < 0:
            return []

        return items[start : end + 1]

    def set(self, key: str, value: str, ex: int | None = None) -> bool:
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO redis_kv (key, value) VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
                """,
                (key, str(value)),
            )
            self._conn.commit()
        return True

    def get(self, key: str) -> str | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT value FROM redis_kv WHERE key = ?",
                (key,),
            ).fetchone()
        return row[0] if row else None

    def delete(self, *keys: str) -> int:
        if not keys:
            return 0
        placeholders = ", ".join("?" for _ in keys)
        with self._lock:
            cur_list = self._conn.execute(
                f"DELETE FROM redis_lists WHERE key IN ({placeholders})",
                tuple(keys),
            )
            cur_kv = self._conn.execute(
                f"DELETE FROM redis_kv WHERE key IN ({placeholders})",
                tuple(keys),
            )
            self._conn.commit()
            return int(cur_list.rowcount + cur_kv.rowcount)

    def close(self) -> None:
        with self._lock:
            self._conn.close()


def create_redis_client():
    """Create a Redis client using local SQLite storage by default (no Docker needed)."""
    if settings.REDIS_MODE == "server":
        return redis.Redis(
            host=settings.REDIS_HOST,
            port=settings.REDIS_PORT,
            decode_responses=True,
        )

    if settings.REDIS_MODE == "auto":
        server_client = redis.Redis(
            host=settings.REDIS_HOST,
            port=settings.REDIS_PORT,
            decode_responses=True,
            socket_connect_timeout=0.5,
        )
        try:
            server_client.ping()
            return server_client
        except redis.RedisError:
            server_client.close()

    return LocalRedisStore(settings.REDIS_LOCAL_DB_PATH)


redis_client = create_redis_client()
