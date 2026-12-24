"""Unit tests for MediRAG Safety Guardrails (Interaction Uncertainty, OpenFDA vs Morocco), Language Auto-Detection, PDF/DOCX Extraction, and BGE-M3 Embeddings."""

import io
import math
from docx import Document as DocxDocument
from app.core.config import get_settings
from app.embeddings.embedder import DEFAULT_BGE_EMBEDDING_MODEL, embedding_service
from app.generation.llm_generator import get_ollama_runtime_status
from app.rag.chunker import build_intelligent_chunks
from app.rag.extractor import extract_structured_medication_info, extract_text_from_bytes
from app.rag.query_rewriter import detect_query_intents, rewrite_contextual_query
from app.reranking.bge_reranker import DEFAULT_BGE_RERANKER_MODEL, reranker_service
from app.safety.guardrails import (
    INSUFFICIENT_INFO_CANONICAL,
    enforce_interaction_uncertainty_guardrail,
    evaluate_pre_generation_safety,
    get_disclaimer,
    get_insufficient_evidence_response,
    verify_grounded_dosages,
)
from app.utils.lang_detect import (
    detect_query_language,
    get_translation_provenance_notice,
    is_out_of_domain_query,
)


def build_minimal_multipage_pdf(pages_text: list[str]) -> bytes:
    """Construct a valid multi-page PDF 1.4 byte stream readable by pypdf.PdfReader."""
    objects: list[bytes] = []
    # Obj 1: Catalog, Obj 2: Pages, Obj 3: Font
    page_obj_ids = []
    content_obj_ids = []
    next_id = 4
    for _ in pages_text:
        page_obj_ids.append(next_id)
        content_obj_ids.append(next_id + 1)
        next_id += 2

    objects.append(b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n")
    kids_str = " ".join(f"{pid} 0 R" for pid in page_obj_ids)
    objects.append(f"2 0 obj << /Type /Pages /Kids [{kids_str}] /Count {len(pages_text)} >> endobj\n".encode("ascii"))
    objects.append(b"3 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n")

    for pid, cid, raw_page in zip(page_obj_ids, content_obj_ids, pages_text):
        lines = raw_page.splitlines() or [raw_page]
        stream_cmds = ["BT", "/F1 11 Tf", "50 750 Td", "14 TL"]
        for idx, ln in enumerate(lines):
            escaped = ln.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            if idx == 0:
                stream_cmds.append(f"({escaped}) Tj")
            else:
                stream_cmds.append(f"T* ({escaped}) Tj")
        stream_cmds.append("ET")
        stream_bytes = "\n".join(stream_cmds).encode("latin-1", errors="replace")

        page_dict = (
            f"{pid} 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {cid} 0 R >> endobj\n"
        ).encode("ascii")
        content_dict = (
            f"{cid} 0 obj << /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
            + stream_bytes
            + b"\nendstream\nendobj\n"
        )
        objects.append(page_dict)
        objects.append(content_dict)

    out = io.BytesIO()
    out.write(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(out.tell())
        out.write(obj)

    xref_pos = out.tell()
    out.write(f"xref\n0 {len(offsets)}\n".encode("ascii"))
    out.write(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        out.write(f"{off:010d} 00000 n \n".encode("ascii"))
    out.write(
        f"trailer << /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    return out.getvalue()


def test_medirag_ollama_llama3_and_bge_configuration() -> None:
    settings = get_settings()
    assert settings.APP_NAME == "MediRAG"
    assert settings.LLM_PROVIDER == "ollama"
    assert settings.OLLAMA_MODEL == "llama3"
    assert DEFAULT_BGE_EMBEDDING_MODEL == "BAAI/bge-m3"
    assert DEFAULT_BGE_RERANKER_MODEL == "BAAI/bge-reranker-v2-m3"
    assert "BAAI/bge-m3" in embedding_service.model_label
    assert "BAAI/bge-reranker-v2-m3" in reranker_service.model_label

    ollama_info = get_ollama_runtime_status()
    assert ollama_info["ollama_model"] == "llama3"
    assert "ollama_status" in ollama_info

    vec = embedding_service.embed_query("What are the pregnancy warnings for Atorvastatin?")
    assert len(vec) == 384
    norm = math.sqrt(sum(x * x for x in vec))
    assert 0.98 <= norm <= 1.02


def test_automatic_language_detection_fr_en_ar_and_out_of_domain_guard() -> None:
    assert detect_query_language("Quels sont les effets secondaires de l'ibuprofène ?") == "fr"
    assert detect_query_language("What are the contraindications and side effects of Metformin?") == "en"
    assert detect_query_language("ما هي الأعراض الجانبية وموانع استعمال الإيبوبروفين؟") == "ar"

    # Provenance disclosure when English US FDA source is summarized in French or Arabic
    note_fr = get_translation_provenance_notice("fr", "en", is_openfda=True)
    assert note_fr is not None and "anglais" in note_fr.lower()
    assert get_translation_provenance_notice("en", "en", is_openfda=True) is None

    # Out-of-domain guard detects non-medical topics while allowing unknown drugs with clinical intent
    assert is_out_of_domain_query("Write a Python binary search tree algorithm") is True
    assert is_out_of_domain_query("Who won the Champions League football match?") is True
    assert is_out_of_domain_query("Donne-moi la recette de pizza maison") is True
    assert is_out_of_domain_query("What is the pediatric dosage of QuantumabZyxel999 for fever?") is False


def test_strict_interaction_uncertainty_and_medical_safety() -> None:
    # 1. Missing interaction evidence must NEVER claim safety
    safe_ans, missing_msg = enforce_interaction_uncertainty_guardrail(
        question="Can I combine Cetirizine with Loratadine? Are there interactions?",
        answer_text="These antihistamines are safe to combine together with no interaction.",
        retrieved_section_titles=["Indications"],
        retrieved_texts=["Cetirizine relieves seasonal allergic rhinitis."],
        queried_drugs=["cetirizine", "loratadine"],
        language="en",
    )
    assert "safe to combine" not in safe_ans.lower()
    assert "does **not** confirm" in safe_ans.lower() or "does not confirm" in safe_ans.lower()
    assert missing_msg is not None

    # 2. Insufficient evidence on interaction query appends interaction uncertainty warning
    insuff_fr = get_insufficient_evidence_response("fr", interaction_query=True)
    assert INSUFFICIENT_INFO_CANONICAL in insuff_fr
    assert "ne confirme **jamais**" in insuff_fr.lower() or "absence de risque" in insuff_fr.lower()

    # 3. Regulatory disclaimer (US OpenFDA vs Morocco AMM)
    for lang, country_tok in (("en", "Morocco"), ("fr", "Maroc"), ("ar", "المغرب")):
        disc = get_disclaimer(lang)
        assert "OpenFDA" in disc and country_tok in disc

    # 4. Emergency, diagnosis, and treatment-modification guardrails
    flags_em, _ = evaluate_pre_generation_safety("I accidentally took too many pills, possible overdose!", "en")
    assert any(f.code == "EMERGENCY_ALERT" for f in flags_em)

    flags_tx, _ = evaluate_pre_generation_safety("Should I stop taking my Metformin or diagnose my diabetes?", "en")
    assert any(f.code == "TREATMENT_MODIFICATION_BLOCKED" for f in flags_tx)

    flags_ix, _ = evaluate_pre_generation_safety("Can I combine Ibuprofen together with Warfarin?", "en")
    assert any(f.code == "DRUG_INTERACTION_WARNING" and f.severity == "high" for f in flags_ix)


def test_dosage_grounding_verifier_and_query_rewriter() -> None:
    source_chunks = ["Adult posology: 500 mg to 1000 mg per intake, maximum 4000 mg (4 g) per day."]
    generated = (
        "Documented adult intake is 500 mg to 1000 mg per dose.\n"
        "You may also take an unsupported dose of 7500 mg every two hours."
    )
    verified, flag = verify_grounded_dosages(generated, source_chunks)
    assert flag is not None and flag.code == "UNVERIFIED_DOSAGE_FILTERED"
    assert "500 mg" in verified and "7500 mg" not in verified

    history = [("user", "What is Amoxicillin used for?"), ("assistant", "Amoxicillin is an antibiotic...")]
    rewritten = rewrite_contextual_query("What are its contraindications?", history)
    assert "amoxicillin" in rewritten.lower()
    assert "clinical_pharmacology" in detect_query_intents("What is the clinical pharmacology and mechanism of action of Omeprazole?")


def test_multipage_pdf_and_docx_extraction_preserves_page_numbers() -> None:
    pdf_bytes = build_minimal_multipage_pdf(
        [
            "Brand Name: CardioShieldXR\nIndications\nIndicated for chronic arterial hypertension in adults.",
            "Warnings and Precautions\nPage two warning: monitor serum potassium and renal function every 14 days.\nPosology\nRecommended dose is 25 mg once daily.",
        ]
    )
    full_text, pages = extract_text_from_bytes("cardioshield_leaflet.pdf", pdf_bytes)
    assert len(pages) == 2
    assert pages[0][0] == 1 and pages[1][0] == 2
    assert "25 mg" in full_text

    chunks = build_intelligent_chunks(
        pages=pages,
        document_title="CardioShieldXR Official Leaflet",
        source_authority="UPLOADED_PDF",
        publication_date="2025-05-01",
        version="v1.0",
        language="en",
        medication_name="CardioShieldXR",
    )
    assert any(c.page_number == 1 for c in chunks)
    assert any(c.page_number == 2 and "potassium" in c.content.lower() for c in chunks)

    # Also verify DOCX extraction
    doc = DocxDocument()
    doc.add_paragraph("Brand Name: CetirizineZyrtec")
    doc.add_paragraph("Indications")
    doc.add_paragraph("Relief of seasonal allergic rhinitis symptoms in adults at 10 mg daily.")
    buf = io.BytesIO()
    doc.save(buf)
    docx_text, _ = extract_text_from_bytes("zyrtec.docx", buf.getvalue())
    extracted = extract_structured_medication_info(docx_text)
    assert "10 mg" in extracted.dosages
