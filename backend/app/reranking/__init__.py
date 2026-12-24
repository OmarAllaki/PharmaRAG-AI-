"""Modular Cross-Encoder Reranking package (BAAI/bge-reranker-v2-m3)."""

from app.reranking.bge_reranker import DEFAULT_BGE_RERANKER_MODEL, RerankerService, reranker_service

__all__ = ["DEFAULT_BGE_RERANKER_MODEL", "RerankerService", "reranker_service"]
