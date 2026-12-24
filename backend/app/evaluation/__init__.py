"""Modular IR & RAG Quantitative Evaluation package (Recall@K, MRR, Precision@K, Faithfulness, Answer Relevance, Citations)."""

from app.evaluation.evaluator import (
    get_or_run_latest_evaluation,
    load_eval_dataset,
    run_evaluation_benchmark,
)

__all__ = [
    "get_or_run_latest_evaluation",
    "load_eval_dataset",
    "run_evaluation_benchmark",
]
