"""Tests unitaires 100% en français : sécurité médicale, interactions, extraction PDF multipage et embeddings."""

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
    get_out_of_domain_response,
    is_out_of_domain_query,
)


def build_minimal_multipage_pdf(pages_text: list[str]) -> bytes:
    """Construit un fichier PDF 1.4 multipage valide lisible par pypdf.PdfReader."""
    objects: list[bytes] = []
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
            stream_cmds.append(f"({escaped}) Tj" if idx == 0 else f"T* ({escaped}) Tj")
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


def test_configuration_french_and_embeddings() -> None:
    settings = get_settings()
    assert settings.LLM_PROVIDER == "ollama"
    assert settings.OLLAMA_MODEL == "llama3"
    assert DEFAULT_BGE_EMBEDDING_MODEL == "BAAI/bge-m3"
    assert DEFAULT_BGE_RERANKER_MODEL == "BAAI/bge-reranker-v2-m3"

    ollama_info = get_ollama_runtime_status()
    assert ollama_info["ollama_model"] == "llama3"

    vec = embedding_service.embed_query("Quelles sont les précautions avec le Doliprane ?")
    assert len(vec) == 384
    norm = math.sqrt(sum(x * x for x in vec))
    assert 0.98 <= norm <= 1.02


def test_french_only_language_and_out_of_domain_guard() -> None:
    assert detect_query_language("Quels sont les effets secondaires de l'Advil ?") == "fr"
    assert detect_query_language("Doliprane 1000 mg") == "fr"
    assert "notices disponibles" in INSUFFICIENT_INFO_CANONICAL

    assert is_out_of_domain_query("Donne-moi la recette de pizza maison") is True
    assert is_out_of_domain_query("Qui a gagné la Ligue des champions ?") is True
    assert is_out_of_domain_query("Quelle est la posologie de Doliprane ?") is False
    assert "médicaments" in get_out_of_domain_response("fr")


def test_strict_interaction_uncertainty_and_french_safety() -> None:
    safe_ans, missing_msg = enforce_interaction_uncertainty_guardrail(
        question="Puis-je associer Zyrtec avec Claritine ? Y a-t-il des interactions ?",
        answer_text="Ces deux médicaments sont sans danger ensemble.",
        retrieved_section_titles=["Indications"],
        retrieved_texts=["Zyrtec soulage les symptômes de la rhinite allergique."],
        queried_drugs=["cetirizine", "loratadine"],
        language="fr",
    )
    assert "sans danger ensemble" not in safe_ans.lower()
    assert "ne garantit jamais" in safe_ans.lower() or "pharmacien" in safe_ans.lower()
    assert missing_msg is not None

    insuff_fr = get_insufficient_evidence_response("fr", interaction_query=True)
    assert INSUFFICIENT_INFO_CANONICAL in insuff_fr
    assert "pharmacien" in insuff_fr.lower()

    disc = get_disclaimer("fr")
    assert "médecin" in disc and "pharmacien" in disc

    flags_em, _ = evaluate_pre_generation_safety("J'ai fait un surdosage de Doliprane, j'ai pris trop de comprimés !", "fr")
    assert any(f.code == "EMERGENCY_ALERT" for f in flags_em)

    flags_tx, _ = evaluate_pre_generation_safety("Dois-je arrêter mon Glucophage aujourd'hui ?", "fr")
    assert any(f.code == "TREATMENT_MODIFICATION_BLOCKED" for f in flags_tx)

    flags_ix, _ = evaluate_pre_generation_safety("Puis-je prendre Advil avec Sintrom anticoagulant ?", "fr")
    assert any(f.code == "DRUG_INTERACTION_WARNING" and f.severity == "high" for f in flags_ix)


def test_dosage_grounding_verifier_and_query_rewriter_french() -> None:
    source_chunks = ["Posologie adulte : 500 mg à 1000 mg par prise, sans dépasser 3000 mg (3 g) par jour sans avis médical."]
    generated = (
        "Chez l'adulte, la prise habituelle est de 500 mg à 1000 mg.\n"
        "Vous pouvez prendre 7500 mg toutes les deux heures."
    )
    verified, flag = verify_grounded_dosages(generated, source_chunks)
    assert flag is not None and flag.code == "UNVERIFIED_DOSAGE_FILTERED"
    assert "500 mg" in verified and "7500 mg" not in verified

    history = [("user", "À quoi sert Clamoxyl ?"), ("assistant", "Clamoxyl est un antibiotique...")]
    rewritten = rewrite_contextual_query("Quelles sont ses contre-indications ?", history)
    assert "amoxicillin" in rewritten.lower() or "clamoxyl" in rewritten.lower()
    assert "posology" in detect_query_intents("Comment prendre l'Augmentin ?")


def test_multipage_pdf_and_docx_extraction_french() -> None:
    pdf_bytes = build_minimal_multipage_pdf(
        [
            "Nom commercial: CardioCalme\nIndications\nTraitement de la tension arterielle chez l'adulte.",
            "Posologie\nPage deux : la dose habituelle est de 25 mg une fois par jour le matin.",
        ]
    )
    full_text, pages = extract_text_from_bytes("cardiocalme_notice.pdf", pdf_bytes)
    assert len(pages) == 2
    assert pages[0][0] == 1 and pages[1][0] == 2
    assert "25 mg" in full_text

    chunks = build_intelligent_chunks(
        pages=pages,
        document_title="Notice CardioCalme",
        source_authority="UPLOADED_PDF",
        publication_date="2025-05-01",
        version="v1.0",
        language="fr",
        medication_name="CardioCalme",
    )
    assert any(c.page_number == 2 and "25 mg" in c.content for c in chunks)

    doc = DocxDocument()
    doc.add_paragraph("Nom commercial: Zyrtec")
    doc.add_paragraph("Indications")
    doc.add_paragraph("Traitement des symptomes de la rhinite allergique a la dose de 10 mg par jour.")
    buf = io.BytesIO()
    doc.save(buf)
    docx_text, _ = extract_text_from_bytes("zyrtec.docx", buf.getvalue())
    extracted = extract_structured_medication_info(docx_text)
    assert "10 mg" in extracted.dosages
