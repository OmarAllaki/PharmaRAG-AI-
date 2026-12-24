"""Backward-compatible RAG retriever bridge re-exporting from app.retrieval.hybrid_retriever."""

from app.retrieval.hybrid_retriever import (
    RetrievedChunkCandidate,
    document_accessible_to_caller,
    retrieve_candidates,
)

__all__ = ["RetrievedChunkCandidate", "document_accessible_to_caller", "retrieve_candidates"]
