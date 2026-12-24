"""Modular Multilingual Embedding package (BAAI/bge-m3)."""

from app.embeddings.embedder import DEFAULT_BGE_EMBEDDING_MODEL, EmbeddingService, embedding_service

__all__ = ["DEFAULT_BGE_EMBEDDING_MODEL", "EmbeddingService", "embedding_service"]
