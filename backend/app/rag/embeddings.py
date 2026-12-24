"""Backward-compatible RAG embeddings bridge re-exporting BAAI/bge-m3 EmbeddingService."""

from app.embeddings.embedder import DEFAULT_BGE_EMBEDDING_MODEL, EmbeddingService, embedding_service

__all__ = ["DEFAULT_BGE_EMBEDDING_MODEL", "EmbeddingService", "embedding_service"]
