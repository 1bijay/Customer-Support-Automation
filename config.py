import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, Field, field_validator

load_dotenv()

_BASE_DIR = Path(__file__).resolve().parent


class Settings(BaseModel):
    """Centralized, validated application configuration."""

    model_config = ConfigDict(frozen=True)

    # Paths
    BASE_DIR: Path = Field(default=_BASE_DIR)
    FRONTEND_DIR: Path = Field(default=_BASE_DIR / "frontend")
    DOCUMENTS_DIR: Path = Field(
        default_factory=lambda: Path(
            os.getenv("DOCUMENTS_DIR", str(_BASE_DIR / "rag" / "documents"))
        )
    )
    MANIFEST_PATH: Path = Field(
        default_factory=lambda: Path(
            os.getenv(
                "MANIFEST_PATH",
                str(_BASE_DIR / "rag" / "indexed_manifest.json"),
            )
        )
    )

    # LLM Settings
    GROQ_API_KEY: str | None = Field(
        default_factory=lambda: os.getenv("GROQ_API_KEY")
    )
    NVIDIA_API_KEY: str | None = Field(
        default_factory=lambda: os.getenv("NVIDIA_API_KEY")
    )
    NVIDIA_API_BASE: str = Field(
        default_factory=lambda: os.getenv(
            "NVIDIA_API_BASE",
            "https://integrate.api.nvidia.com/v1",
        ).rstrip("/")
    )
    LLM_MODEL: str = Field(
        default_factory=lambda: os.getenv("LLM_MODEL", "openai/gpt-oss-20b")
    )
    LLM_TEMPERATURE: float = Field(
        default_factory=lambda: float(os.getenv("LLM_TEMPERATURE", "0"))
    )

    # Embeddings & RAG Settings
    EMBEDDING_MODEL_NAME: str = Field(
        default_factory=lambda: os.getenv(
            "EMBEDDING_MODEL_NAME",
            "nvidia/nemotron-3.5-embed-1b",
        )
    )
    EMBEDDING_VECTOR_SIZE: int = Field(
        default_factory=lambda: int(os.getenv("EMBEDDING_VECTOR_SIZE", "2048"))
    )
    CHUNK_SIZE: int = Field(
        default_factory=lambda: int(os.getenv("CHUNK_SIZE", "500"))
    )
    CHUNK_OVERLAP: int = Field(
        default_factory=lambda: int(os.getenv("CHUNK_OVERLAP", "100"))
    )
    RAG_TOP_K: int = Field(
        default_factory=lambda: int(os.getenv("RAG_TOP_K", "3"))
    )
    ALLOWED_DOCUMENT_EXTENSIONS: frozenset[str] = frozenset({".txt", ".md"})

    # Qdrant Settings ("local" uses embedded persistent disk storage; "server" connects to Docker/remote)
    QDRANT_MODE: Literal["local", "server"] = Field(
        default_factory=lambda: os.getenv("QDRANT_MODE", "local").lower()
    )
    QDRANT_PATH: Path = Field(
        default_factory=lambda: Path(
            os.getenv("QDRANT_PATH", str(_BASE_DIR / "rag" / "qdrant_storage"))
        )
    )
    QDRANT_HOST: str = Field(
        default_factory=lambda: os.getenv("QDRANT_HOST", "localhost")
    )
    QDRANT_PORT: int = Field(
        default_factory=lambda: int(os.getenv("QDRANT_PORT", "6333"))
    )
    QDRANT_COLLECTION_NAME: str = Field(
        default_factory=lambda: os.getenv(
            "QDRANT_COLLECTION_NAME",
            "support_knowledge",
        )
    )

    # MySQL Settings
    MYSQL_HOST: str = Field(
        default_factory=lambda: os.getenv("MYSQL_HOST", "localhost")
    )
    MYSQL_PORT: int = Field(
        default_factory=lambda: int(os.getenv("MYSQL_PORT", "3306"))
    )
    MYSQL_USER: str = Field(
        default_factory=lambda: os.getenv("MYSQL_USER", "root")
    )
    MYSQL_PASSWORD: str = Field(
        default_factory=lambda: os.getenv("MYSQL_PASSWORD", "")
    )
    MYSQL_DATABASE: str = Field(
        default_factory=lambda: os.getenv(
            "MYSQL_DATABASE",
            "enterprise_support",
        )
    )

    # Redis Settings ("local" uses persistent SQLite storage; "server" connects to Redis server; "auto" falls back to local)
    REDIS_MODE: Literal["local", "server", "auto"] = Field(
        default_factory=lambda: os.getenv("REDIS_MODE", "local").lower()
    )
    REDIS_LOCAL_DB_PATH: Path = Field(
        default_factory=lambda: Path(
            os.getenv(
                "REDIS_LOCAL_DB_PATH",
                str(_BASE_DIR / "memory" / "chat_memory.db"),
            )
        )
    )
    REDIS_HOST: str = Field(
        default_factory=lambda: os.getenv("REDIS_HOST", "localhost")
    )
    REDIS_PORT: int = Field(
        default_factory=lambda: int(os.getenv("REDIS_PORT", "6379"))
    )

    # API & UI Settings
    API_URL: str = Field(
        default_factory=lambda: os.getenv(
            "API_URL",
            "http://127.0.0.1:8000",
        )
    )
    DEFAULT_CUSTOMER_ID: int = Field(
        default_factory=lambda: int(os.getenv("DEFAULT_CUSTOMER_ID", "2"))
    )

    @field_validator("API_URL")
    @classmethod
    def _strip_trailing_slash(cls, value: str) -> str:
        return value.rstrip("/")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()


settings = get_settings()
