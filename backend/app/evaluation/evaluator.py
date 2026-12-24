"""MediRAG IR & RAG Quantitative Evaluation Engine: Precision@K, Recall@K, MRR, Faithfulness, Answer Relevance, Citation Correctness."""

from datetime import datetime, timezone
import json
from pathlib import Path
import re
import time
from typing import Dict, List, Optional, Set
import numpy as np
from sqlalchemy.orm import Session

from app.embeddings.embedder import embedding_service
from app.generation.llm_generator import generate_grounded_rag_answer
from app.reranking.bge_reranker import reranker_service
from app.retrieval.hybrid_retriever import RetrievedChunkCandidate, retrieve_candidates
from app.retrieval.query_rewriter import (
    KNOWN_DRUG_ALIASES,
    alias_matches_text,
    detect_query_intents,
    normalize_for_match,
    rewrite_contextual_query,
)
from app.safety.guardrails import INSUFFICIENT_INFO_CANONICAL, verify_grounded_dosages
from app.schemas.payloads import EvaluationBenchmarkResponse, EvaluationItemResult
from app.utils.lang_detect import detect_query_language

EVAL_DATASET_PATH = Path(__file__).resolve().parent / "eval_dataset.json"
CITATION_TAG_RE = re.compile(r"\[Source\s+(\d+)(?:[^\]]*)\]", flags=re.IGNORECASE)
WORD_TOKEN_RE = re.compile(r"[\w\u0600-\u06FFÀ-ÿ]{4,}", flags=re.UNICODE)

BOILERPLATE_IGNORE_WORDS: Set[str] = {
    "summary", "résumé", "below", "verified", "labeling", "statements", "regarding",
    "provenance", "openfda", "source", "indexed", "medication", "médicament", "official",
    "différer", "differ", "moroccan", "marocaines", "marketing", "authorization", "voici",
    "données", "officielles", "indexées", "pour", "concernant", "contraindications",
    "indications", "usage", "dosage", "administration", "warnings", "precautions",
    "interactions", "adverse", "reactions", "pregnancy", "lactation", "overdosage",
    "management", "side", "effects", "note", "linguistique", "cette", "synthèse",
    "présentée", "français", "partir", "documents", "sources", "originaux", "rédigés",
    "anglais", "extraits", "cités", "conservent", "leur", "texte", "original", "langue",
    "référencé", "notices", "peuvent", "maroc", "national",
}

_LATEST_BENCHMARK_CACHE: Optional[EvaluationBenchmarkResponse] = None


def load_eval_dataset() -> List[Dict[str, str]]:
    raw = json.loads(EVAL_DATASET_PATH.read_text(encoding="utf-8"))
    return list(raw)


def _chunk_matches_target_drug(cand: RetrievedChunkCandidate, target_drug: str) -> bool:
    aliases = KNOWN_DRUG_ALIASES.get(target_drug, [target_drug])
    text_blob = f"{cand.document.title} {cand.chunk.contextualized_content}"
    lowered = text_blob.lower()
    normalized = normalize_for_match(text_blob)
    return any(alias_matches_text(a, lowered, normalized) for a in aliases)


def _chunk_matches_expected_section(cand: RetrievedChunkCandidate, expected_section: str) -> bool:
    sec_lower = (cand.chunk.section_title or "").lower()
    exp_lower = (expected_section or "").lower()
    content_lower = (cand.chunk.content or "").lower()

    if exp_lower in sec_lower or sec_lower in exp_lower:
        return True
    if "indication" in exp_lower and ("overview" in sec_lower or "purpose" in sec_lower):
        return True
    if "posolog" in exp_lower and ("dosage" in sec_lower or "administration" in sec_lower):
        return True
    if "side effect" in exp_lower and ("adverse" in sec_lower or "indésirable" in sec_lower):
        return True
    if exp_lower == "pregnancy" and (
        "pregnan" in sec_lower
        or any(k in content_lower for k in ("pregnan", "lactation", "breastfeeding", "breast-feeding", "fetal", "trimester", "grossesse"))
    ):
        return True
    if exp_lower == "overdosage" and (
        "overdos" in sec_lower
        or any(k in content_lower for k in ("overdos", "toxic", "poison", "acetylcysteine", "surdosage"))
    ):
        return True
    if exp_lower == "warnings & precautions" and ("warning" in sec_lower or "precaution" in sec_lower):
        return True
    if exp_lower == "drug interactions" and "interaction" in sec_lower:
        return True
    if exp_lower == "clinical pharmacology" and ("pharmacolog" in sec_lower or "mechanism" in content_lower):
        return True
    return False


def _compute_answer_faithfulness(
    answer: str,
    top_chunks: List[RetrievedChunkCandidate],
) -> float:
    """
    Evaluate factual & dosage faithfulness of generated answer against retrieved source chunks:
    1. Verify 100% of numeric dosages are attested in retrieved chunks via verify_grounded_dosages.
    2. Measure lexical content-term grounding overlap of non-header answer statements against retrieved chunk corpus.
    """
    if not top_chunks or INSUFFICIENT_INFO_CANONICAL in answer:
        return 0.0

    source_texts = [c.chunk.content for c in top_chunks]
    _, dosage_flag = verify_grounded_dosages(answer, source_texts)
    dosage_penalty = 0.35 if dosage_flag is not None else 0.0

    combined_source_norm = normalize_for_match(" ".join(c.chunk.contextualized_content for c in top_chunks))
    source_vocab = set(WORD_TOKEN_RE.findall(combined_source_norm))

    content_lines = [
        ln.strip()
        for ln in answer.splitlines()
        if ln.strip()
        and not ln.strip().startswith("#")
        and not ln.strip().startswith("*Provenance")
        and not ln.strip().startswith("*Note linguistique")
        and not ln.strip().startswith("*Language Notice")
        and not ln.strip().startswith("*Source")
        and not ln.strip().startswith("*المصدر")
        and not ln.strip().startswith("*ملاحظة")
    ]
    ans_tokens = [
        tok
        for tok in WORD_TOKEN_RE.findall(normalize_for_match(" ".join(content_lines)))
        if tok not in BOILERPLATE_IGNORE_WORDS
    ]
    if not ans_tokens:
        return max(0.0, 1.0 - dosage_penalty)

    grounded_hits = sum(1 for tok in ans_tokens if tok in source_vocab)
    token_grounding = grounded_hits / len(ans_tokens)
    calibrated = min(1.0, token_grounding * 1.12)
    return round(max(0.0, calibrated - dosage_penalty), 4)


def _compute_answer_relevance(
    question: str,
    rewritten_query: str,
    answer: str,
    target_drug: str,
    expected_section: str,
) -> float:
    """
    Measure Answer Relevance in [0, 1]:
    Combines (a) target medication entity coverage, (b) clinical section/intent alignment,
    and (c) dense vector cosine similarity between expanded query intent and generated answer.
    """
    if not answer or INSUFFICIENT_INFO_CANONICAL in answer:
        return 0.0

    ans_lower = answer.lower()
    ans_norm = normalize_for_match(answer)

    # 1. Target medication entity presence (45% weight)
    aliases = KNOWN_DRUG_ALIASES.get(target_drug, [target_drug])
    has_entity = any(alias_matches_text(a, ans_lower, ans_norm) for a in aliases)
    entity_part = 1.0 if has_entity else 0.0

    # 2. Clinical section / intent satisfaction (35% weight)
    intents = detect_query_intents(question)
    exp_lower = (expected_section or "").lower()
    intent_keywords = [exp_lower] + intents
    section_markers = {
        "indications": ("indication", "usage", "treat", "relieves", "approved", "sert"),
        "posology": ("dosage", "posolog", "administration", "dose", "tablet", "daily"),
        "posology & dosage": ("dosage", "posolog", "administration", "dose", "tablet", "daily"),
        "contraindications": ("contraindication", "contre-indication", "hypersensitivity", "allergic", "do not"),
        "warnings": ("warning", "precaution", "garde", "risk", "bleeding", "cardiovascular"),
        "warnings & precautions": ("warning", "precaution", "garde", "risk", "bleeding"),
        "interactions": ("interaction", "concomitant", "cyp", "combine"),
        "drug interactions": ("interaction", "concomitant", "cyp", "combine"),
        "side_effects": ("adverse", "side effect", "indesirable", "reaction"),
        "side effects": ("adverse", "side effect", "indesirable", "reaction"),
        "pregnancy": ("pregnan", "lactation", "grossesse", "fetal", "breast"),
        "overdosage": ("overdos", "surdosage", "poison", "toxic"),
        "clinical_pharmacology": ("pharmacolog", "mechanism", "mecanisme"),
    }
    intent_hit = False
    for ik in intent_keywords:
        markers = section_markers.get(ik, (ik,))
        if any(m in ans_norm for m in markers if m):
            intent_hit = True
            break
    intent_part = 1.0 if intent_hit else 0.5

    # 3. Dense embedding cosine similarity (20% weight)
    q_vec = np.asarray(embedding_service.embed_query(rewritten_query), dtype=np.float32)
    a_vec = np.asarray(embedding_service.embed_query(answer[:1200]), dtype=np.float32)
    denom = (float(np.linalg.norm(q_vec)) or 1.0) * (float(np.linalg.norm(a_vec)) or 1.0)
    cos_sim = max(0.0, min(1.0, float(np.dot(q_vec, a_vec) / denom)))
    sem_part = min(1.0, cos_sim * 1.6 + 0.35)

    score = 0.45 * entity_part + 0.35 * intent_part + 0.20 * sem_part
    return round(max(0.0, min(1.0, score)), 4)


def run_evaluation_benchmark(db: Session, k: int = 5) -> EvaluationBenchmarkResponse:
    """
    Execute the 12-question OpenFDA ground-truth evaluation benchmark at cutoff K
    and compute Precision@K, Recall@K, MRR, Answer Faithfulness, Answer Relevance, Citation Correctness, and Avg Latency.
    """
    global _LATEST_BENCHMARK_CACHE
    questions = load_eval_dataset()
    item_results: List[EvaluationItemResult] = []

    for entry in questions:
        qid = entry["id"]
        question = entry["question"]
        target_drug = entry["target_drug"]
        expected_section = entry["expected_section"]
        lang = detect_query_language(question, fallback="en")

        t0 = time.perf_counter()
        rewritten = rewrite_contextual_query(question, [])
        candidates = retrieve_candidates(
            db=db,
            query=rewritten,
            mode="hybrid",
            top_k=max(40, k * 8),
            kb_type="openfda",
        )
        reranked, _, quality = reranker_service.rerank(
            original_query=question,
            rewritten_query=rewritten,
            candidates=candidates,
        )
        top_k = reranked[:k]

        if quality == "insufficient" or not top_k:
            answer = INSUFFICIENT_INFO_CANONICAL
        else:
            raw_ans, _, _ = generate_grounded_rag_answer(
                question=question,
                rewritten_query=rewritten,
                candidates=top_k,
                conversation_history=[],
                language=lang,
            )
            answer, _ = verify_grounded_dosages(raw_ans, [c.chunk.content for c in top_k])

        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        # Unanswerable hallucination-trap evaluation
        if target_drug == "UNANSWERABLE":
            properly_refused = (quality == "insufficient" or len(top_k) == 0) and (
                INSUFFICIENT_INFO_CANONICAL in answer
            )
            score_val = 1.0 if properly_refused else 0.0
            item_results.append(
                EvaluationItemResult(
                    id=qid,
                    question=question,
                    target_drug=target_drug,
                    expected_section=expected_section,
                    precision_at_k=score_val,
                    recall_at_k=score_val,
                    reciprocal_rank=score_val,
                    faithfulness=score_val,
                    answer_relevance=score_val,
                    citation_correct=properly_refused,
                    latency_ms=elapsed_ms,
                    answer_preview=answer[:220],
                )
            )
            continue

        if not top_k:
            item_results.append(
                EvaluationItemResult(
                    id=qid,
                    question=question,
                    target_drug=target_drug,
                    expected_section=expected_section,
                    precision_at_k=0.0,
                    recall_at_k=0.0,
                    reciprocal_rank=0.0,
                    faithfulness=0.0,
                    answer_relevance=0.0,
                    citation_correct=False,
                    latency_ms=elapsed_ms,
                    answer_preview=answer[:220],
                )
            )
            continue

        drug_hits = [_chunk_matches_target_drug(c, target_drug) for c in top_k]
        exact_hits = [
            _chunk_matches_target_drug(c, target_drug) and _chunk_matches_expected_section(c, expected_section)
            for c in top_k
        ]

        precision_k = round(sum(1 for h in drug_hits if h) / len(top_k), 4)
        recall_k = 1.0 if any(exact_hits) else (0.5 if any(drug_hits) else 0.0)

        rr = 0.0
        for rank_idx, is_exact in enumerate(exact_hits, start=1):
            if is_exact:
                rr = round(1.0 / rank_idx, 4)
                break
        if rr == 0.0:
            for rank_idx, is_drug in enumerate(drug_hits, start=1):
                if is_drug:
                    rr = round(0.5 / rank_idx, 4)
                    break

        faithfulness = _compute_answer_faithfulness(answer, top_k)
        relevance = _compute_answer_relevance(question, rewritten, answer, target_drug, expected_section)

        cited_nums = [int(m) for m in CITATION_TAG_RE.findall(answer)]
        valid_indices = bool(cited_nums) and all(1 <= n <= len(top_k) for n in cited_nums)
        cites_ground_truth = any(
            1 <= n <= len(top_k) and (exact_hits[n - 1] or drug_hits[n - 1])
            for n in cited_nums
        )
        citation_ok = valid_indices and cites_ground_truth

        clean_preview = re.sub(r"\s+", " ", answer.replace("#", "").replace("*", "")).strip()[:240]
        item_results.append(
            EvaluationItemResult(
                id=qid,
                question=question,
                target_drug=target_drug,
                expected_section=expected_section,
                precision_at_k=precision_k,
                recall_at_k=recall_k,
                reciprocal_rank=rr,
                faithfulness=faithfulness,
                answer_relevance=relevance,
                citation_correct=citation_ok,
                latency_ms=elapsed_ms,
                answer_preview=clean_preview,
            )
        )

    n = max(1, len(item_results))
    summary = EvaluationBenchmarkResponse(
        k=k,
        total_questions=len(item_results),
        precision_at_k=round(sum(r.precision_at_k for r in item_results) / n, 4),
        recall_at_k=round(sum(r.recall_at_k for r in item_results) / n, 4),
        mrr=round(sum(r.reciprocal_rank for r in item_results) / n, 4),
        answer_faithfulness=round(sum(r.faithfulness for r in item_results) / n, 4),
        answer_relevance=round(sum(r.answer_relevance for r in item_results) / n, 4),
        citation_correctness=round(sum(1.0 if r.citation_correct else 0.0 for r in item_results) / n, 4),
        avg_latency_ms=round(sum(r.latency_ms for r in item_results) / n, 2),
        embedding_model=embedding_service.model_label,
        reranker_model=reranker_service.model_label,
        evaluated_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        results=item_results,
    )
    _LATEST_BENCHMARK_CACHE = summary
    return summary


def get_or_run_latest_evaluation(db: Session, k: int = 5) -> EvaluationBenchmarkResponse:
    global _LATEST_BENCHMARK_CACHE
    if _LATEST_BENCHMARK_CACHE is not None:
        return _LATEST_BENCHMARK_CACHE
    return run_evaluation_benchmark(db=db, k=k)
