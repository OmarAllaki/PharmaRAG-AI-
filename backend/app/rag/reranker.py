"""Backward-compatible RAG reranker bridge re-exporting from app.reranking.bge_reranker."""

from app.reranking.bge_reranker import DEFAULT_BGE_RERANKER_MODEL, RerankerService, reranker_service

__all__ = ["DEFAULT_BGE_RERANKER_MODEL", "RerankerService", "reranker_service"]
