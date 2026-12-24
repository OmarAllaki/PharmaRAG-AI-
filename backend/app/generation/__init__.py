"""Modular Grounded Pharmaceutical Generation package (Ollama Llama 3 + Grounded Extractive Fallback)."""

from app.generation.llm_generator import (
    FOLLOW_UP_TEMPLATES,
    discover_active_llm_provider,
    generate_grounded_rag_answer,
    generate_grounded_rag_answer_with_meta,
    get_ollama_runtime_status,
)

__all__ = [
    "FOLLOW_UP_TEMPLATES",
    "discover_active_llm_provider",
    "generate_grounded_rag_answer",
    "generate_grounded_rag_answer_with_meta",
    "get_ollama_runtime_status",
]
