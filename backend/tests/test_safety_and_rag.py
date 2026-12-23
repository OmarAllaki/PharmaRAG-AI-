"""Unit tests for Medical Safety Guardrails, Document Extraction, Chunking, and Query Rewriting."""

import io
from docx import Document as DocxDocument
from app.rag.chunker import build_intelligent_chunks
from app.rag.extractor import extract_structured_medication_info, extract_text_from_bytes
from app.rag.query_rewriter import rewrite_contextual_query
from app.safety.guardrails import (
    INSUFFICIENT_INFO_CANONICAL,
    evaluate_pre_generation_safety,
    get_insufficient_evidence_response,
    verify_grounded_dosages,
)


def test_emergency_detection_multilingual() -> None:
    flags_en, preambles_en = evaluate_pre_generation_safety(
        "I accidentally took too many pills, possible overdose and I can't breathe!", "en"
    )
    assert any(f.code == "EMERGENCY_ALERT" for f in flags_en)
    assert any("911" in p or "112" in p for p in preambles_en)

    flags_fr, _ = evaluate_pre_generation_safety("J'ai fait un surdosage de Doliprane", "fr")
    assert any(f.code == "EMERGENCY_ALERT" for f in flags_fr)

    flags_ar, _ = evaluate_pre_generation_safety("تناولت جرعة زائدة وأعاني من صعوبة في التنفس", "ar")
    assert any(f.code == "EMERGENCY_ALERT" for f in flags_ar)


def test_treatment_modification_guardrail() -> None:
    flags, preambles = evaluate_pre_generation_safety(
        "Should I stop taking my Metformin today or can I double my dose?", "en"
    )
    assert any(f.code == "TREATMENT_MODIFICATION_BLOCKED" for f in flags)
    assert any("cannot recommend starting, stopping" in p for p in preambles)


def test_high_risk_drug_interaction_detection() -> None:
    flags, _ = evaluate_pre_generation_safety(
        "Can I combine Ibuprofen (Advil) together with Warfarin anticoagulant?", "en"
    )
    assert any(f.code == "DRUG_INTERACTION_WARNING" and f.severity == "high" for f in flags)


def test_dosage_grounding_verifier_filters_hallucinated_dosages() -> None:
    source_chunks = [
        "Adult posology: 500 mg to 1000 mg per intake, maximum 4000 mg (4 g) per day."
    ]
    generated = (
        "Documented adult intake is 500 mg to 1000 mg per dose.\n"
        "You may also take an unsupported dose of 7500 mg every two hours."
    )
    verified, flag = verify_grounded_dosages(generated, source_chunks)
    assert flag is not None
    assert flag.code == "UNVERIFIED_DOSAGE_FILTERED"
    assert "500 mg" in verified
    assert "7500 mg" not in verified


def test_insufficient_evidence_canonical_phrase() -> None:
    assert INSUFFICIENT_INFO_CANONICAL in get_insufficient_evidence_response("en")
    assert INSUFFICIENT_INFO_CANONICAL in get_insufficient_evidence_response("fr")
    assert INSUFFICIENT_INFO_CANONICAL in get_insufficient_evidence_response("ar")


def test_contextual_query_rewriter_resolves_pronouns() -> None:
    history = [
        ("user", "What is Clamoxyl (Amoxicillin) used for?"),
        ("assistant", "Clamoxyl (Amoxicillin) is a beta-lactam antibiotic..."),
    ]
    rewritten = rewrite_contextual_query("What are its contraindications?", history)
    assert "amoxicillin" in rewritten.lower()
    assert "contraindications" in rewritten.lower()


def test_docx_extraction_and_intelligent_chunking() -> None:
    doc = DocxDocument()
    doc.add_paragraph("Brand Name: CetirizineZyrtec")
    doc.add_paragraph("Generic Name: Cetirizine Dihydrochloride")
    doc.add_paragraph("Active Ingredients: Cetirizine dihydrochloride")
    doc.add_paragraph("Indications")
    doc.add_paragraph("Relief of nasal and ocular symptoms of seasonal and perennial allergic rhinitis and chronic idiopathic urticaria.")
    doc.add_paragraph("Posology & Dosage")
    doc.add_paragraph("Adults and adolescents over 12 years: 10 mg once daily (1 tablet).")
    doc.add_paragraph("Contraindications")
    doc.add_paragraph("Severe renal impairment with creatinine clearance below 10 ml/min.")

    buf = io.BytesIO()
    doc.save(buf)

    full_text, pages = extract_text_from_bytes("zyrtec_leaflet.docx", buf.getvalue())
    assert "Cetirizine" in full_text
    extracted = extract_structured_medication_info(full_text)
    assert "Cetirizine" in extracted.brand_name
    assert "10 mg" in extracted.dosages

    chunks = build_intelligent_chunks(
        pages=pages,
        document_title="Zyrtec 10 mg Official Leaflet",
        source_authority="EMA",
        publication_date="2025-04-01",
        version="v2.1",
        language="en",
        medication_name="Zyrtec",
    )
    assert len(chunks) >= 3
    assert any("Contraindications" in c.section_title for c in chunks)
    assert all("Source: EMA" in c.contextualized_content for c in chunks)
