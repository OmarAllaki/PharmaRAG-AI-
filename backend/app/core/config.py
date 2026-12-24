"""MediRAG Application Configuration powered by environment variables."""

from functools import lru_cache
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "MediRAG"
    APP_ENV: str = "development"
    APP_DEBUG: bool = False
    API_PREFIX: str = "/api"
    API_V1_PREFIX: str = "/api/v1"
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:3000,http://127.0.0.1:5173"

    # Security — loaded from environment (.env); fallback only for local dev/tests
    JWT_SECRET_KEY: str = "dev-local-only-ephemeral-secret-override-via-env-in-prod-2026"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    INITIAL_ADMIN_EMAIL: str = "admin@pharmarag.ai"
    INITIAL_ADMIN_PASSWORD: str = "PharmaAdmin2026!"

    # Database & Redis
    DATABASE_URL: str = "sqlite:///./pharmarag_local.db"
    REDIS_URL: str = "redis://localhost:6379/0"
    CACHE_TTL_SECONDS: int = 900

    # Embeddings & Reranker (Multilingual BGE-M3 + BGE-Reranker-v2-M3)
    EMBEDDING_MODEL_NAME: str = "BAAI/bge-m3"
    RERANKER_MODEL_NAME: str = "BAAI/bge-reranker-v2-m3"
    EMBEDDING_DIMENSION: int = 384
    USE_LIGHTWEIGHT_EMBEDDINGS: bool = False

    # LLM Settings — Default: Local Ollama with Llama 3 (configurable via env)
    LLM_PROVIDER: str = "ollama"
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "llama3"
    LLM_API_KEY: str = ""
    LLM_BASE_URL: str = "https://api.openai.com/v1"
    LLM_MODEL_NAME: str = "llama3"
    LLM_TEMPERATURE: float = 0.0

    # RAG Settings
    CHUNK_SIZE: int = 750
    CHUNK_OVERLAP: int = 120
    TOP_K_RETRIEVAL: int = 8
    TOP_K_RERANK: int = 5
    MIN_CONFIDENCE_THRESHOLD: float = 0.22
    HYBRID_SEMANTIC_WEIGHT: float = 0.65

    # Uploads
    UPLOAD_DIR: str = "./uploads"
    MAX_UPLOAD_SIZE_MB: int = 20

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def is_postgres(self) -> bool:
        return self.DATABASE_URL.startswith("postgresql")


@lru_cache
def get_settings() -> Settings:
    return Settings()
