"""Standalone CLI Runner for MediRAG Quantitative RAG Evaluation (Recall@K, MRR, Faithfulness, Answer Relevance)."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


def main() -> int:
    parser = argparse.ArgumentParser(description="Run MediRAG OpenFDA Quantitative IR & RAG Evaluation Benchmark.")
    parser.add_argument("--k", type=int, default=5, help="Top-K cutoff for Recall@K, Precision@K, and MRR (default: 5)")
    parser.add_argument("--output", type=str, default="", help="Optional file path to save full JSON evaluation report")
    parser.add_argument("--fast", action="store_true", help="Use fast deterministic offline evaluation mode")
    args = parser.parse_args()

    if args.fast:
        os.environ["USE_LIGHTWEIGHT_EMBEDDINGS"] = "true"
        os.environ["DISABLE_OLLAMA_PROBE"] = "true"

    if "DATABASE_URL" not in os.environ:
        default_db = BACKEND_DIR / "pharmarag_local.db"
        os.environ["DATABASE_URL"] = f"sqlite:///{default_db.as_posix()}"

    from app.database import SessionLocal, init_db
    from app.evaluation.evaluator import run_evaluation_benchmark
    from app.services.seed_data import seed_initial_data

    init_db()
    with SessionLocal() as db:
        seed_initial_data(db)
        report = run_evaluation_benchmark(db=db, k=max(1, min(args.k, 10)))

    print("=" * 88)
    print(f"MediRAG — Quantitative RAG Evaluation Benchmark (K = {report.k}, Questions = {report.total_questions})")
    print("=" * 88)
    print(f"  Embedding Model      : {report.embedding_model}")
    print(f"  Reranker Model       : {report.reranker_model}")
    print(f"  Recall@{report.k:<14}: {report.recall_at_k * 100:6.2f}%  ({report.recall_at_k:.4f})")
    print(f"  Precision@{report.k:<11}: {report.precision_at_k * 100:6.2f}%  ({report.precision_at_k:.4f})")
    print(f"  MRR                  : {report.mrr * 100:6.2f}%  ({report.mrr:.4f})")
    print(f"  Answer Faithfulness  : {report.answer_faithfulness * 100:6.2f}%  ({report.answer_faithfulness:.4f})")
    print(f"  Answer Relevance     : {report.answer_relevance * 100:6.2f}%  ({report.answer_relevance:.4f})")
    print(f"  Citation Correctness : {report.citation_correctness * 100:6.2f}%  ({report.citation_correctness:.4f})")
    print(f"  Avg Query Latency    : {report.avg_latency_ms:.2f} ms")
    print("-" * 88)
    for item in report.results:
        cite_str = "PASS" if item.citation_correct else "FAIL"
        print(
            f"  {item.id:<7} | {item.target_drug:<22} | {item.expected_section:<22} | "
            f"R@{report.k}={item.recall_at_k:.2f} RR={item.reciprocal_rank:.2f} "
            f"Faith={item.faithfulness:.2f} Rel={item.answer_relevance:.2f} Cite={cite_str}"
        )
    print("=" * 88)

    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report.model_dump(), indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"Saved JSON report to: {out_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
