"""MediRAG End-to-End Ingestion, Multilingual Query (with Pipeline Trace & User/Session Isolation), and Summarization Orchestrator."""

import logging
import time
from typing import Any, Dict, List, Literal, Optional, Tuple
from sqlalchemy.orm import Session
from app.core.cache import cache_service
from app.embeddings.embedder import embedding_service
from app.generation.llm_generator import FOLLOW_UP_TEMPLATES, generate_grounded_rag_answer_with_meta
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
from app.rag.extractor import (
    extract_structured_medication_info,
    extract_text_from_bytes,
    segment_into_clinical_sections,
)
from app.reranking.bge_reranker import reranker_service
from app.retrieval.hybrid_retriever import RetrievedChunkCandidate, retrieve_candidates
from app.retrieval.query_rewriter import extract_drug_mentions, rewrite_contextual_query
from app.safety.guardrails import (
    enforce_interaction_uncertainty_guardrail,
    evaluate_pre_generation_safety,
    get_disclaimer,
    get_insufficient_evidence_response,
    is_interaction_question,
    verify_grounded_dosages,
)
from app.schemas.payloads import (
    ChatAskRequest,
    ChatAskResponse,
    DocumentSummaryResponse,
    SafetyFlag,
    SourceCitation,
)
from app.utils.lang_detect import (
    detect_query_language,
    get_out_of_domain_response,
    is_out_of_domain_query,
)

logger = logging.getLogger("medirag.pipeline")


def _candidates_to_citations(candidates: List[RetrievedChunkCandidate]) -> List[SourceCitation]:
    citations: List[SourceCitation] = []
    for cand in candidates:
        doc = cand.document
        doc_meta = doc.extracted_metadata or {}
        prod_ids = doc_meta.get("product_identifiers") or {}
        source_url = doc.source_url or prod_ids.get("dailymed_url") or prod_ids.get("openfda_url")
        orig_lang = str(doc_meta.get("original_language") or doc.language or "en")
        citations.append(
            SourceCitation(
                chunk_id=cand.chunk.id,
                document_id=doc.id,
                document_title=doc.title,
                source_authority=doc.source_authority,
                source_url=source_url,
                original_language=orig_lang,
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
    source_authority: str = "UPLOADED_PDF",
    source_url: Optional[str] = None,
    publication_date: str = "2025-01-01",
    version: str = "v1.0",
    language: str = "en",
    uploaded_by: Optional[str] = None,
    linked_medication: Optional[Medication] = None,
    kb_type: str = "openfda",
) -> Document:
    """
    Full ingestion pipeline for PDF / DOCX / TXT documents:
    1. Extract & clean text per page (preserving exact PDF page numbers).
    2. Extract structured medication metadata (isolated when kb_type='uploaded_pdf').
    3. Build contextualized section-aware chunks with page_number metadata.
    4. Compute dense 384-d BGE-M3 embeddings.
    5. Persist Document + DocumentChunks into PostgreSQL (pgvector) / SQLite & invalidate query cache.
    """
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "txt"
    stage = "extraction"
    doc: Optional[Document] = None

    try:
        full_text, pages = extract_text_from_bytes(filename, file_bytes)

        stage = "entity_extraction"
        extracted = extract_structured_medication_info(full_text, fallback_title=title or filename)
        resolved_title = (title or "").strip() or f"{extracted.brand_name} — Official Document"

        is_isolated_pdf = kb_type == "uploaded_pdf" or source_authority.upper() in ("UPLOADED_PDF", "USER_PDF")
        effective_kb_type = "uploaded_pdf" if is_isolated_pdf else kb_type

        medication = linked_medication
        if medication is None and not is_isolated_pdf:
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
                    purpose=extracted.purpose,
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
                    clinical_pharmacology=extracted.clinical_pharmacology,
                    pregnancy=extracted.pregnancy,
                    overdosage=extracted.overdosage,
                    primary_source_authority=source_authority.upper(),
                    language=language,
                )
                db.add(medication)
                db.flush()

        meta_dump = extracted.model_dump()
        meta_dump["kb_type"] = effective_kb_type
        meta_dump["original_language"] = language
        meta_dump["page_count"] = max(1, len(pages))

        doc = Document(
            filename=filename,
            file_type=ext,
            title=resolved_title,
            kb_type=effective_kb_type,
            source_authority=source_authority.upper(),
            source_url=source_url,
            publication_date=publication_date,
            version=version,
            language=language,
            status="processing",
            raw_text=full_text,
            extracted_metadata=meta_dump,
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
            c_meta = dict(p_chunk.metadata)
            c_meta["kb_type"] = effective_kb_type
            c_meta["original_language"] = language
            c_meta["page_number"] = p_chunk.page_number
            if uploaded_by:
                c_meta["user_id"] = uploaded_by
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
                    metadata_json=c_meta,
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
    session_id: Optional[str] = None,
) -> ChatAskResponse:
    """
    Execute end-to-end conversational RAG with automatic FR/EN/AR language detection,
    out-of-domain guard, KB & user/session isolation, section filtering, BGE reranking,
    interaction-uncertainty safety enforcement, and full pipeline trace telemetry.
    """
    started = time.perf_counter()

    # Automatic multilingual detection (FR / EN / AR) from question text, falling back to payload.language or 'fr'
    detected_lang = detect_query_language(payload.question, fallback=payload.language or "fr")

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
            language=detected_lang,
        )
        db.add(conversation)
        db.flush()

    history_pairs: List[Tuple[str, str]] = [
        (m.role, m.content) for m in conversation.messages[-6:]
    ]

    user_msg = Message(
        conversation_id=conversation.id,
        role="user",
        content=payload.question,
    )
    db.add(user_msg)
    db.flush()

    kb_type = getattr(payload, "kb_type", "openfda") or "openfda"
    section_filter = getattr(payload, "section_filter", None)

    # 0. Out-of-domain non-pharmaceutical query refusal guard
    if is_out_of_domain_query(payload.question) and not payload.document_id and not payload.medication_id:
        refusal_answer = get_out_of_domain_response(detected_lang)
        safety_flags = [
            SafetyFlag(
                code="INSUFFICIENT_EVIDENCE",
                severity="info",
                message="Out-of-domain non-pharmaceutical question refused; MediRAG never generates ungrounded general-knowledge answers.",
            )
        ]
        latency_ms = round((time.perf_counter() - started) * 1000.0, 2)
        pipeline_trace: Dict[str, Any] = {
            "original_query": payload.question,
            "rewritten_query": payload.question,
            "detected_language": detected_lang,
            "original_source_language": "en",
            "kb_type": kb_type,
            "retrieval_mode": payload.retrieval_mode,
            "section_filter": section_filter or "all",
            "candidate_chunks_retrieved": 0,
            "reranked_chunks_used": 0,
            "top_semantic_score": 0.0,
            "top_bm25_score": 0.0,
            "top_rerank_score": 0.0,
            "confidence_score": 0.0,
            "retrieval_quality": "insufficient",
            "embedding_model": embedding_service.model_label,
            "reranker_model": reranker_service.model_label,
            "generation_mode": "out_of_domain_guardrail",
            "dosage_verification": "verified_grounded",
            "cache_hit": False,
            "latency_ms": latency_ms,
        }
        assistant_msg = Message(
            conversation_id=conversation.id,
            role="assistant",
            content=refusal_answer,
            confidence_score=0.0,
            retrieval_quality="insufficient",
            citations=[],
            safety_flags=[f.model_dump() for f in safety_flags],
        )
        db.add(assistant_msg)
        db.add(
            RAGQueryLog(
                user_id=user_id,
                original_query=payload.question,
                rewritten_query=payload.question,
                retrieval_mode=payload.retrieval_mode,
                language=detected_lang,
                retrieved_chunks_count=0,
                confidence_score=0.0,
                latency_ms=latency_ms,
                cache_hit=False,
                safety_flags=[f.model_dump() for f in safety_flags],
            )
        )
        db.commit()
        db.refresh(assistant_msg)
        return ChatAskResponse(
            conversation_id=conversation.id,
            message_id=assistant_msg.id,
            question=payload.question,
            rewritten_query=payload.question,
            answer=refusal_answer,
            language=detected_lang,
            detected_language=detected_lang,
            original_source_language="en",
            confidence_score=0.0,
            retrieval_quality="insufficient",
            retrieval_mode=payload.retrieval_mode,
            citations=[],
            safety_flags=safety_flags,
            missing_information_notice="Out-of-domain non-pharmaceutical query.",
            follow_up_suggestions=FOLLOW_UP_TEMPLATES.get(detected_lang, FOLLOW_UP_TEMPLATES["en"]),
            pipeline_trace=pipeline_trace,
            disclaimer=get_disclaimer(detected_lang),
            latency_ms=latency_ms,
            cache_hit=False,
        )

    safety_flags, safety_preambles = evaluate_pre_generation_safety(payload.question, detected_lang)
    rewritten_query = rewrite_contextual_query(payload.question, history_pairs)
    interaction_query = is_interaction_question(payload.question)
    enforce_isolation = kb_type in ("uploaded_pdf", "all") or bool(payload.document_id)

    cache_key = cache_service.build_key(
        "rag",
        {
            "q": rewritten_query,
            "mode": payload.retrieval_mode,
            "kb": kb_type,
            "sec": section_filter,
            "auth": payload.source_authority,
            "doc": payload.document_id,
            "med": payload.medication_id,
            "lang": detected_lang,
            "owner": f"{user_id}:{session_id or ''}" if enforce_isolation else "public",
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
        generation_mode = cached.get("generation_mode", "grounded_extractive_fallback (ollama offline)")
        cache_hit = True
    else:
        cache_hit = False
        candidates = retrieve_candidates(
            db=db,
            query=rewritten_query,
            mode=payload.retrieval_mode,
            kb_type=kb_type,
            section_filter=section_filter,
            source_authority=payload.source_authority,
            document_id=payload.document_id,
            medication_id=payload.medication_id,
            language=detected_lang,
            owner_user_id=user_id,
            owner_session_id=session_id,
            enforce_upload_isolation=enforce_isolation,
        )
        retrieved_count = len(candidates)
        top_sem = max((c.semantic_score for c in candidates), default=0.0)
        top_bm25 = max((c.bm25_score for c in candidates), default=0.0)

        reranked, confidence_score, retrieval_quality = reranker_service.rerank(
            original_query=payload.question,
            rewritten_query=rewritten_query,
            candidates=candidates,
            is_scoped=bool(payload.document_id or payload.medication_id),
        )
        top_rerank = max((c.rerank_score for c in reranked), default=0.0)

        if retrieval_quality == "insufficient" or not reranked:
            core_answer = get_insufficient_evidence_response(
                detected_lang,
                interaction_query=interaction_query,
            )
            citations = []
            missing_notice = (
                "No documented interaction record was found in the selected knowledge base; missing documentation does NOT confirm absence of clinical risk."
                if interaction_query
                else "No indexed pharmaceutical documents in the selected knowledge base satisfied the reliability threshold."
            )
            follow_ups = FOLLOW_UP_TEMPLATES.get(detected_lang, FOLLOW_UP_TEMPLATES["en"])
            generation_mode = "insufficient_evidence_guardrail"
        else:
            raw_answer, missing_notice, follow_ups, generation_mode = generate_grounded_rag_answer_with_meta(
                question=payload.question,
                rewritten_query=rewritten_query,
                candidates=reranked,
                conversation_history=history_pairs,
                language=detected_lang,
            )
            verified_answer, dosage_flag = verify_grounded_dosages(
                raw_answer,
                [c.chunk.content for c in reranked],
            )
            if dosage_flag is not None:
                safety_flags.append(dosage_flag)

            # Enforce strict Section 5 & 11 interaction-uncertainty rule
            safe_answer, interaction_missing = enforce_interaction_uncertainty_guardrail(
                question=payload.question,
                answer_text=verified_answer,
                retrieved_section_titles=[c.chunk.section_title for c in reranked],
                retrieved_texts=[c.chunk.contextualized_content for c in reranked],
                queried_drugs=extract_drug_mentions(rewritten_query),
                language=detected_lang,
            )
            if interaction_missing and not missing_notice:
                missing_notice = interaction_missing

            core_answer = safe_answer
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
                "generation_mode": generation_mode,
            },
        )

    if retrieval_quality == "insufficient":
        safety_flags.append(
            SafetyFlag(
                code="INSUFFICIENT_EVIDENCE",
                severity="info",
                message="Sources in selected knowledge base are insufficient to answer reliably; hallucination prevented.",
            )
        )

    original_source_lang = citations[0].original_language if citations else "en"
    final_answer = "\n\n---\n\n".join(safety_preambles + [core_answer]) if safety_preambles else core_answer
    latency_ms = round((time.perf_counter() - started) * 1000.0, 2)

    pipeline_trace = {
        "original_query": payload.question,
        "rewritten_query": rewritten_query,
        "detected_language": detected_lang,
        "original_source_language": original_source_lang,
        "kb_type": kb_type,
        "retrieval_mode": payload.retrieval_mode,
        "section_filter": section_filter or "all",
        "candidate_chunks_retrieved": retrieved_count,
        "reranked_chunks_used": len(citations),
        "top_semantic_score": round(top_sem, 4),
        "top_bm25_score": round(top_bm25, 4),
        "top_rerank_score": round(top_rerank, 4),
        "confidence_score": confidence_score,
        "retrieval_quality": retrieval_quality,
        "embedding_model": embedding_service.model_label,
        "reranker_model": reranker_service.model_label,
        "generation_mode": generation_mode,
        "dosage_verification": (
            "filtered_unverified_dosage"
            if any(f.code == "UNVERIFIED_DOSAGE_FILTERED" for f in safety_flags)
            else "verified_grounded"
        ),
        "cache_hit": cache_hit,
        "latency_ms": latency_ms,
    }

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
        language=detected_lang,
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
        language=detected_lang,
        detected_language=detected_lang,
        original_source_language=original_source_lang,
        confidence_score=confidence_score,
        retrieval_quality=retrieval_quality,
        retrieval_mode=payload.retrieval_mode,
        citations=citations,
        safety_flags=safety_flags,
        missing_information_notice=missing_notice,
        follow_up_suggestions=follow_ups,
        pipeline_trace=pipeline_trace,
        disclaimer=get_disclaimer(detected_lang),
        latency_ms=latency_ms,
        cache_hit=cache_hit,
    )


def summarize_pharmaceutical_document(
    db: Session,
    document: Document,
    language: Literal["en", "fr", "ar"] = "en",
) -> DocumentSummaryResponse:
    """Produce a grounded clinical summary and structured extraction with page-level citations from an indexed document."""
    extracted = extract_structured_medication_info(document.raw_text, fallback_title=document.title)
    sections = segment_into_clinical_sections(document.raw_text)

    chunks = (
        db.query(DocumentChunk)
        .filter(DocumentChunk.document_id == document.id)
        .order_by(DocumentChunk.chunk_index.asc())
        .limit(8)
        .all()
    )

    orig_lang = str((document.extracted_metadata or {}).get("original_language") or document.language or "en")
    citations = [
        SourceCitation(
            chunk_id=ch.id,
            document_id=document.id,
            document_title=document.title,
            source_authority=document.source_authority,
            source_url=document.source_url,
            original_language=orig_lang,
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
    kb_badge = getattr(document, "kb_type", "openfda")
    page_cnt = (document.extracted_metadata or {}).get("page_count") or max((ch.page_number for ch in chunks), default=1)

    exec_lines = [
        f"### {h_title}: {document.title}",
        f"- **{h_src}**: `{document.source_authority}` | KB `{kb_badge}` | Pages: `{page_cnt}` | Version `{document.version}` | Published `{document.publication_date}`",
        f"- **{h_ing}**: {ing_str}",
        f"- **{h_dos}**: {dos_str}",
    ]
    if extracted.purpose:
        exec_lines.append(f"- **Purpose**: {extracted.purpose[:320]}")
    if extracted.indications:
        exec_lines.append(f"- **Indications**: {extracted.indications[:420]}")
    if extracted.contraindications:
        exec_lines.append(f"- **Contraindications**: {extracted.contraindications[:420]}")
    if extracted.warnings_precautions:
        exec_lines.append(f"- **Warnings & Precautions**: {extracted.warnings_precautions[:420]}")
    if extracted.side_effects:
        exec_lines.append(f"- **Adverse Reactions / Side Effects**: {extracted.side_effects[:420]}")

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
