"""End-to-end RAG Ingestion, Query, Summarization, and Comparison Orchestrator."""

import logging
import time
from typing import Dict, List, Literal, Optional, Tuple
from sqlalchemy.orm import Session
from app.core.cache import cache_service
from app.models.entities import (
    Conversation,
    Document,
    DocumentChunk,
    Medication,
    Message,
    ProcessingError,
    RAGQueryLog,
)
from app.rag.chunker import build_intelligent_chunks
from app.rag.embeddings import embedding_service
from app.rag.extractor import (
    extract_structured_medication_info,
    extract_text_from_bytes,
    segment_into_clinical_sections,
)
from app.rag.generator import FOLLOW_UP_TEMPLATES, generate_grounded_rag_answer
from app.rag.query_rewriter import rewrite_contextual_query
from app.rag.reranker import reranker_service
from app.rag.retriever import RetrievedChunkCandidate, retrieve_candidates
from app.safety.guardrails import (
    evaluate_pre_generation_safety,
    get_disclaimer,
    get_insufficient_evidence_response,
    verify_grounded_dosages,
)
from app.schemas.payloads import (
    ChatAskRequest,
    ChatAskResponse,
    DocumentSummaryResponse,
    SafetyFlag,
    SourceCitation,
)

logger = logging.getLogger("pharmarag.pipeline")


def _candidates_to_citations(candidates: List[RetrievedChunkCandidate]) -> List[SourceCitation]:
    citations: List[SourceCitation] = []
    for cand in candidates:
        doc = cand.document
        citations.append(
            SourceCitation(
                chunk_id=cand.chunk.id,
                document_id=doc.id,
                document_title=doc.title,
                source_authority=doc.source_authority,
                publication_date=doc.publication_date,
                version=doc.version,
                section_title=cand.chunk.section_title,
                page_number=cand.chunk.page_number,
                excerpt=cand.chunk.content[:650],
                semantic_score=cand.semantic_score,
                bm25_score=cand.bm25_score,
                rerank_score=cand.rerank_score,
            )
        )
    return citations


def ingest_pharmaceutical_document(
    db: Session,
    filename: str,
    file_bytes: bytes,
    title: Optional[str] = None,
    source_authority: str = "LEAFLET",
    source_url: Optional[str] = None,
    publication_date: str = "2025-01-01",
    version: str = "v1.0",
    language: str = "en",
    uploaded_by: Optional[str] = None,
    linked_medication: Optional[Medication] = None,
) -> Document:
    """
    Full ingestion pipeline:
    1. Extract & clean text from PDF / DOCX / TXT.
    2. Extract structured medication metadata & sync/create Medication record.
    3. Build contextualized section-aware chunks.
    4. Compute dense 384-d embeddings.
    5. Persist Document + DocumentChunks into PostgreSQL (pgvector) & invalidate query cache.
    Logs structured ProcessingError rows if any stage fails.
    """
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "txt"
    stage = "extraction"
    doc: Optional[Document] = None

    try:
        full_text, pages = extract_text_from_bytes(filename, file_bytes)

        stage = "entity_extraction"
        extracted = extract_structured_medication_info(full_text, fallback_title=title or filename)
        resolved_title = (title or "").strip() or f"{extracted.brand_name} — Official Leaflet"

        medication = linked_medication
        if medication is None:
            existing_med = (
                db.query(Medication)
                .filter(
                    (Medication.brand_name.ilike(extracted.brand_name))
                    | (Medication.generic_name.ilike(extracted.generic_name))
                )
                .first()
            )
            if existing_med:
                medication = existing_med
            else:
                medication = Medication(
                    brand_name=extracted.brand_name[:255],
                    generic_name=extracted.generic_name[:255],
                    active_ingredients=extracted.active_ingredients or [extracted.generic_name],
                    therapeutic_class="Pharmaceutical Monograph",
                    dosage_forms=", ".join(extracted.dosages[:4]) if extracted.dosages else "See official leaflet",
                    indications=extracted.indications or "Refer to indexed official leaflet.",
                    posology=(
                        f"Documented strengths: {', '.join(extracted.dosages)}. Refer to official posology section."
                        if extracted.dosages
                        else "Refer to official posology section."
                    ),
                    contraindications=extracted.contraindications or "Refer to indexed official leaflet.",
                    warnings_precautions=extracted.warnings_precautions or "Refer to indexed official leaflet.",
                    interactions=extracted.interactions or "Refer to indexed official leaflet.",
                    side_effects=extracted.side_effects or "Refer to indexed official leaflet.",
                    primary_source_authority=source_authority.upper(),
                    language=language,
                )
                db.add(medication)
                db.flush()

        doc = Document(
            filename=filename,
            file_type=ext,
            title=resolved_title,
            source_authority=source_authority.upper(),
            source_url=source_url,
            publication_date=publication_date,
            version=version,
            language=language,
            status="processing",
            raw_text=full_text,
            extracted_metadata=extracted.model_dump(),
            medication_id=medication.id if medication else None,
            uploaded_by=uploaded_by,
        )
        db.add(doc)
        db.flush()

        stage = "chunking"
        processed_chunks = build_intelligent_chunks(
            pages=pages,
            document_title=resolved_title,
            source_authority=source_authority.upper(),
            publication_date=publication_date,
            version=version,
            language=language,
            medication_name=medication.brand_name if medication else extracted.brand_name,
        )
        if not processed_chunks:
            raise ValueError("Document produced zero valid chunks after segmentation.")

        stage = "embedding"
        vectors = embedding_service.embed_texts([c.contextualized_content for c in processed_chunks])

        stage = "indexing"
        for p_chunk, vec in zip(processed_chunks, vectors):
            db.add(
                DocumentChunk(
                    document_id=doc.id,
                    medication_id=medication.id if medication else None,
                    chunk_index=p_chunk.chunk_index,
                    section_title=p_chunk.section_title,
                    page_number=p_chunk.page_number,
                    content=p_chunk.content,
                    contextualized_content=p_chunk.contextualized_content,
                    embedding=vec,
                    metadata_json=p_chunk.metadata,
                )
            )

        doc.chunk_count = len(processed_chunks)
        doc.status = "indexed"
        db.commit()
        db.refresh(doc)
        cache_service.invalidate_prefix("pharmarag:rag:")
        return doc

    except Exception as exc:
        db.rollback()
        logger.error("Ingestion failed at stage '%s' for '%s': %s", stage, filename, exc)
        err_entry = ProcessingError(
            document_id=doc.id if doc and doc.id else None,
            filename=filename,
            stage=stage,
            error_message=str(exc),
            resolved=False,
        )
        db.add(err_entry)
        db.commit()
        raise ValueError(f"Document ingestion failed during {stage}: {exc}") from exc


def execute_rag_chat(
    db: Session,
    user_id: str,
    payload: ChatAskRequest,
) -> ChatAskResponse:
    """Execute end-to-end conversational RAG with safety triage, hybrid retrieval, reranking, and dosage grounding."""
    started = time.perf_counter()

    # 1. Load or create Conversation
    conversation: Optional[Conversation] = None
    if payload.conversation_id:
        conversation = (
            db.query(Conversation)
            .filter(Conversation.id == payload.conversation_id, Conversation.user_id == user_id)
            .first()
        )

    if conversation is None:
        title = payload.question.strip()[:80]
        conversation = Conversation(
            user_id=user_id,
            title=title,
            language=payload.language,
        )
        db.add(conversation)
        db.flush()

    history_pairs: List[Tuple[str, str]] = [
        (m.role, m.content) for m in conversation.messages[-6:]
    ]

    # Persist User Message
    user_msg = Message(
        conversation_id=conversation.id,
        role="user",
        content=payload.question,
    )
    db.add(user_msg)
    db.flush()

    # 2. Pre-generation Medical Safety Guardrails
    safety_flags, safety_preambles = evaluate_pre_generation_safety(payload.question, payload.language)

    # 3. Contextual Query Rewriting
    rewritten_query = rewrite_contextual_query(payload.question, history_pairs)

    # 4. Check Redis/Memory Cache (keyed by rewritten query + filters + language)
    cache_key = cache_service.build_key(
        "rag",
        {
            "q": rewritten_query,
            "mode": payload.retrieval_mode,
            "auth": payload.source_authority,
            "doc": payload.document_id,
            "med": payload.medication_id,
            "lang": payload.language,
        },
    )
    cached = cache_service.get(cache_key)

    if cached is not None:
        citations = [SourceCitation(**c) for c in cached["citations"]]
        confidence_score = cached["confidence_score"]
        retrieval_quality = cached["retrieval_quality"]
        core_answer = cached["core_answer"]
        missing_notice = cached["missing_notice"]
        follow_ups = cached["follow_ups"]
        top_sem = cached["top_sem"]
        top_bm25 = cached["top_bm25"]
        top_rerank = cached["top_rerank"]
        retrieved_count = cached["retrieved_count"]
        cache_hit = True
    else:
        cache_hit = False
        candidates = retrieve_candidates(
            db=db,
            query=rewritten_query,
            mode=payload.retrieval_mode,
            source_authority=payload.source_authority,
            document_id=payload.document_id,
            medication_id=payload.medication_id,
            language=payload.language,
        )
        retrieved_count = len(candidates)
        top_sem = max((c.semantic_score for c in candidates), default=0.0)
        top_bm25 = max((c.bm25_score for c in candidates), default=0.0)

        reranked, confidence_score, retrieval_quality = reranker_service.rerank(
            original_query=payload.question,
            rewritten_query=rewritten_query,
            candidates=candidates,
        )
        top_rerank = max((c.rerank_score for c in reranked), default=0.0)

        if retrieval_quality == "insufficient" or not reranked:
            core_answer = get_insufficient_evidence_response(payload.language)
            citations = []
            missing_notice = "No indexed pharmaceutical documents satisfied the minimum reliability threshold."
            follow_ups = FOLLOW_UP_TEMPLATES.get(payload.language, FOLLOW_UP_TEMPLATES["en"])
        else:
            raw_answer, missing_notice, follow_ups = generate_grounded_rag_answer(
                question=payload.question,
                rewritten_query=rewritten_query,
                candidates=reranked,
                conversation_history=history_pairs,
                language=payload.language,
            )
            # Post-generation dosage grounding verification
            verified_answer, dosage_flag = verify_grounded_dosages(
                raw_answer,
                [c.chunk.content for c in reranked],
            )
            if dosage_flag is not None:
                safety_flags.append(dosage_flag)
            core_answer = verified_answer
            citations = _candidates_to_citations(reranked)

        cache_service.set(
            cache_key,
            {
                "citations": [c.model_dump() for c in citations],
                "confidence_score": confidence_score,
                "retrieval_quality": retrieval_quality,
                "core_answer": core_answer,
                "missing_notice": missing_notice,
                "follow_ups": follow_ups,
                "top_sem": top_sem,
                "top_bm25": top_bm25,
                "top_rerank": top_rerank,
                "retrieved_count": retrieved_count,
            },
        )

    if retrieval_quality == "insufficient":
        safety_flags.append(
            SafetyFlag(
                code="INSUFFICIENT_EVIDENCE",
                severity="info",
                message="Sources in repository are insufficient to answer reliably; hallucination prevented.",
            )
        )

    # Combine urgent safety preambles (Emergency / Treatment guardrail / Interaction alert) with grounded answer
    final_answer = "\n\n---\n\n".join(safety_preambles + [core_answer]) if safety_preambles else core_answer
    latency_ms = round((time.perf_counter() - started) * 1000.0, 2)

    assistant_msg = Message(
        conversation_id=conversation.id,
        role="assistant",
        content=final_answer,
        confidence_score=confidence_score,
        retrieval_quality=retrieval_quality,
        citations=[c.model_dump() for c in citations],
        safety_flags=[f.model_dump() for f in safety_flags],
    )
    db.add(assistant_msg)

    query_log = RAGQueryLog(
        user_id=user_id,
        original_query=payload.question,
        rewritten_query=rewritten_query,
        retrieval_mode=payload.retrieval_mode,
        language=payload.language,
        retrieved_chunks_count=retrieved_count,
        top_semantic_score=top_sem,
        top_bm25_score=top_bm25,
        top_rerank_score=top_rerank,
        confidence_score=confidence_score,
        latency_ms=latency_ms,
        cache_hit=cache_hit,
        safety_flags=[f.model_dump() for f in safety_flags],
    )
    db.add(query_log)
    db.commit()
    db.refresh(assistant_msg)

    return ChatAskResponse(
        conversation_id=conversation.id,
        message_id=assistant_msg.id,
        question=payload.question,
        rewritten_query=rewritten_query,
        answer=final_answer,
        language=payload.language,
        confidence_score=confidence_score,
        retrieval_quality=retrieval_quality,
        retrieval_mode=payload.retrieval_mode,
        citations=citations,
        safety_flags=safety_flags,
        missing_information_notice=missing_notice,
        follow_up_suggestions=follow_ups,
        disclaimer=get_disclaimer(payload.language),
        latency_ms=latency_ms,
        cache_hit=cache_hit,
    )


def summarize_pharmaceutical_document(
    db: Session,
    document: Document,
    language: Literal["en", "fr", "ar"] = "en",
) -> DocumentSummaryResponse:
    """Produce a grounded clinical summary and structured extraction from an indexed document."""
    extracted = extract_structured_medication_info(document.raw_text, fallback_title=document.title)
    sections = segment_into_clinical_sections(document.raw_text)

    chunks = (
        db.query(DocumentChunk)
        .filter(DocumentChunk.document_id == document.id)
        .order_by(DocumentChunk.chunk_index.asc())
        .limit(6)
        .all()
    )

    citations = [
        SourceCitation(
            chunk_id=ch.id,
            document_id=document.id,
            document_title=document.title,
            source_authority=document.source_authority,
            publication_date=document.publication_date,
            version=document.version,
            section_title=ch.section_title,
            page_number=ch.page_number,
            excerpt=ch.content[:500],
            semantic_score=1.0,
            bm25_score=1.0,
            rerank_score=1.0,
        )
        for ch in chunks
    ]

    labels: Dict[str, Tuple[str, str, str, str]] = {
        "en": ("Clinical Document Summary", "Active Ingredients", "Documented Dosages", "Source Origin"),
        "fr": ("Synthèse Documentaire Clinique", "Substances Actives", "Dosages Documentés", "Origine Officielle"),
        "ar": ("ملخص الوثيقة الدوائية", "المواد الفعالة", "الجرعات الموثقة", "المصدر الرسمي"),
    }
    h_title, h_ing, h_dos, h_src = labels.get(language, labels["en"])

    ing_str = ", ".join(extracted.active_ingredients) if extracted.active_ingredients else "Not specified"
    dos_str = ", ".join(extracted.dosages) if extracted.dosages else "See full posology section"

    exec_lines = [
        f"### {h_title}: {document.title}",
        f"- **{h_src}**: `{document.source_authority}` | Version `{document.version}` | Published `{document.publication_date}`",
        f"- **{h_ing}**: {ing_str}",
        f"- **{h_dos}**: {dos_str}",
    ]
    if extracted.indications:
        exec_lines.append(f"- **Indications**: {extracted.indications[:420]}")
    if extracted.contraindications:
        exec_lines.append(f"- **Contraindications**: {extracted.contraindications[:420]}")
    if extracted.warnings_precautions:
        exec_lines.append(f"- **Warnings & Precautions**: {extracted.warnings_precautions[:420]}")
    if extracted.side_effects:
        exec_lines.append(f"- **Side Effects**: {extracted.side_effects[:420]}")

    executive_summary = "\n".join(exec_lines)
    document.summary_cache = executive_summary
    db.commit()

    return DocumentSummaryResponse(
        document_id=document.id,
        document_title=document.title,
        source_authority=document.source_authority,
        publication_date=document.publication_date,
        version=document.version,
        language=language,
        executive_summary=executive_summary,
        structured_extraction=extracted,
        key_sections={k: v[:1200] for k, v in sections.items()},
        citations=citations,
        disclaimer=get_disclaimer(language),
    )
