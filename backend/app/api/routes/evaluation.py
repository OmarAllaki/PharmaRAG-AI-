"""MediRAG Quantitative RAG Evaluation Benchmark endpoints (Recall@K, MRR, Precision@K, Faithfulness, Answer Relevance)."""

from typing import Optional, Tuple
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.routes.session_auth import resolve_caller_context
from app.core.database import get_db
from app.evaluation.evaluator import get_or_run_latest_evaluation, run_evaluation_benchmark
from app.models.entities import User
from app.schemas.payloads import EvaluationBenchmarkResponse

router = APIRouter(prefix="/evaluation", tags=["Quantitative RAG Evaluation"])


@router.post("/run", response_model=EvaluationBenchmarkResponse)
def execute_evaluation_benchmark(
    k: int = Query(default=5, ge=1, le=10, description="Top-K cutoff for IR & RAG evaluation metrics"),
    _: Tuple[User, Optional[str], bool] = Depends(resolve_caller_context),
    db: Session = Depends(get_db),
) -> EvaluationBenchmarkResponse:
    """Run live quantitative evaluation across the 12-question ground-truth OpenFDA benchmark."""
    return run_evaluation_benchmark(db=db, k=k)


@router.get("/latest", response_model=EvaluationBenchmarkResponse)
def get_latest_evaluation_benchmark(
    k: int = Query(default=5, ge=1, le=10),
    db: Session = Depends(get_db),
) -> EvaluationBenchmarkResponse:
    """Return the most recent evaluation benchmark result (auto-computing once if not yet run)."""
    return get_or_run_latest_evaluation(db=db, k=k)
