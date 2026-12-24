"""End-to-end Section 14 API Integration Tests for MediRAG (200+ OpenFDA Labels, /api/* endpoints, PDF Page Isolation, FR/EN/AR Auto-Detect, Evaluation)."""

import io
from typing import Dict
from fastapi.testclient import TestClient
from app.safety.guardrails import INSUFFICIENT_INFO_CANONICAL


def build_minimal_multipage_pdf(pages_text: list[str]) -> bytes:
    """Construct a valid multi-page PDF 1.4 byte stream readable by pypdf.PdfReader."""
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


def test_health_and_200_plus_openfda_ingestion_status(client: TestClient) -> None:
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "healthy"
    assert body["service"] == "MediRAG"
    assert "BAAI/bge-m3" in body["embedding_model"]
    assert "BAAI/bge-reranker-v2-m3" in body["reranker_model"]
    assert body["ollama_model"] == "llama3"

    status_resp = client.get("/api/ingestion/status")
    assert status_resp.status_code == 200
    st = status_resp.json()
    assert st["total_medicines"] >= 200
    assert st["openfda_documents"] >= 200
    assert st["total_chunks"] >= 700
    assert "ollama_status" in st


def test_user_registration_login_and_rbac(client: TestClient) -> None:
    reg = client.post(
        "/api/auth/register",
        json={
            "email": "clinician.test@medirag.ai",
            "password": "StrongPassword2026!",
            "full_name": "Dr. Youssef Alami",
            "preferred_language": "fr",
        },
    )
    assert reg.status_code == 201, reg.text
    token = reg.json()["access_token"]
    user_headers = {"Authorization": f"Bearer {token}"}

    me = client.get("/api/auth/me", headers=user_headers)
    assert me.status_code == 200
    assert me.json()["email"] == "clinician.test@medirag.ai"

    forbidden = client.get("/api/admin/stats", headers=user_headers)
    assert forbidden.status_code == 403


def test_openfda_12_field_medicines_unified_search_and_comparison(client: TestClient) -> None:
    all_meds = client.get("/api/medicines")
    assert all_meds.status_code == 200
    assert len(all_meds.json()) >= 200

    res_acet = client.get("/api/medicines", params={"q": "Acetaminophen"})
    assert res_acet.status_code == 200 and len(res_acet.json()) >= 1
    acet_id = res_acet.json()[0]["id"]

    res_ibu = client.get("/api/medicines", params={"q": "Ibuprofen"})
    assert res_ibu.status_code == 200 and len(res_ibu.json()) >= 1
    ibu_id = res_ibu.json()[0]["id"]

    # Verify 12 Section 2 OpenFDA fields + product_identifiers on GET /api/medicines/{id}
    detail = client.get(f"/api/medicines/{acet_id}")
    assert detail.status_code == 200
    d_json = detail.json()
    assert d_json["primary_source_authority"] == "OPENFDA_US"
    for required_field in (
        "brand_name",
        "generic_name",
        "active_ingredients",
        "purpose",
        "indications",
        "posology",
        "contraindications",
        "warnings_precautions",
        "side_effects",
        "interactions",
        "clinical_pharmacology",
        "pregnancy",
        "overdosage",
        "product_identifiers",
    ):
        assert required_field in d_json
    assert isinstance(d_json["product_identifiers"], dict)
    assert "dailymed.nlm.nih.gov" in (d_json["source_url"] or "")

    # Unified Search: GET /api/search
    u_search = client.get("/api/search", params={"q": "Ibuprofen warnings", "kb_type": "openfda", "limit": 8})
    assert u_search.status_code == 200
    u_data = u_search.json()
    assert len(u_data["medicines"]) >= 1
    assert len(u_data["chunks"]) >= 1
    assert u_data["chunks"][0]["original_language"] == "en"

    # Medication Comparison
    comp = client.post(
        "/api/medications/compare",
        json={"medication_ids": [acet_id, ibu_id], "language": "en"},
    )
    assert comp.status_code == 200
    comp_data = comp.json()
    dim_names = [row["dimension"] for row in comp_data["matrix"]]
    assert "Pregnancy" in dim_names and "Overdosage" in dim_names
    assert "Clinical Pharmacology" in dim_names
    assert "Morocco" in comp_data["disclaimer"]


def test_multilingual_chat_auto_detection_provenance_and_interaction_safety(
    client: TestClient,
    admin_headers: Dict[str, str],
) -> None:
    # 1. French question WITHOUT specifying language -> auto-detects 'fr' & discloses original EN source
    chat_fr = client.post(
        "/api/chat",
        headers=admin_headers,
        json={"question": "Quels sont les effets secondaires et mises en garde de l'ibuprofène ?"},
    )
    assert chat_fr.status_code == 200, chat_fr.text
    fr_body = chat_fr.json()
    assert fr_body["detected_language"] == "fr"
    assert fr_body["language"] == "fr"
    assert fr_body["original_source_language"] == "en"
    assert "En résumé" in fr_body["answer"]
    assert "anglais" in fr_body["answer"].lower()
    assert len(fr_body["citations"]) >= 1
    assert fr_body["citations"][0]["original_language"] == "en"

    # 2. Arabic question WITHOUT specifying language -> auto-detects 'ar'
    chat_ar = client.post(
        "/api/chat",
        headers=admin_headers,
        json={"question": "ما هي دواعي استعمال ميتفورمين؟"},
    )
    assert chat_ar.status_code == 200
    ar_body = chat_ar.json()
    assert ar_body["detected_language"] == "ar"
    assert ar_body["language"] == "ar"
    assert "باختصار" in ar_body["answer"]

    # 3. English question + multi-turn conversation memory
    chat_en = client.post(
        "/api/chat",
        headers=admin_headers,
        json={"question": "What are the contraindications of Amoxicillin?"},
    )
    assert chat_en.status_code == 200
    en_body = chat_en.json()
    assert en_body["detected_language"] == "en"
    assert len(en_body["citations"]) >= 1
    conv_id = en_body["conversation_id"]

    follow_up = client.post(
        "/api/chat",
        headers=admin_headers,
        json={"question": "What are its side effects?", "conversation_id": conv_id},
    )
    assert follow_up.status_code == 200
    assert "amoxicillin" in follow_up.json()["rewritten_query"].lower()

    # 4. Out-of-domain non-medical question must refuse cleanly
    ood = client.post(
        "/api/chat",
        headers=admin_headers,
        json={"question": "Write a Python binary search tree script"},
    )
    assert ood.status_code == 200
    assert ood.json()["retrieval_quality"] == "insufficient"
    assert INSUFFICIENT_INFO_CANONICAL in ood.json()["answer"]

    # 5. Interaction query with undocumented pair must NEVER claim safety
    ix = client.post(
        "/api/chat",
        headers=admin_headers,
        json={"question": "Is there any drug interaction if I combine FictionalDrugAlpha with Cetirizine?"},
    )
    assert ix.status_code == 200
    ix_body = ix.json()
    assert any(f["code"] == "DRUG_INTERACTION_WARNING" for f in ix_body["safety_flags"])
    assert "safe to combine" not in ix_body["answer"].lower()


def test_multipage_pdf_upload_scoped_query_page_numbers_and_user_isolation(
    client: TestClient,
    admin_headers: Dict[str, str],
) -> None:
    pdf_bytes = build_minimal_multipage_pdf(
        [
            "Brand Name: SpecialHospitalProtocol900\nGeneric Name: Protocolumab Alpha\nIndications\nExclusively indicated for refractory neurometabolic syndrome type IV in hospital settings.",
            "Posology and Dosage\nPage two protocol dosage: administer 250 mg once weekly by slow intravenous infusion over 60 minutes.\nContraindications\nContraindicated in active systemic fungal infection.",
        ]
    )

    upload = client.post(
        "/api/documents/upload",
        headers=admin_headers,
        files={"file": ("Hospital_Protocol_900.pdf", pdf_bytes, "application/pdf")},
        data={
            "title": "SpecialHospitalProtocol900 — Uploaded Clinical PDF",
            "source_authority": "UPLOADED_PDF",
            "language": "en",
        },
    )
    assert upload.status_code == 201, upload.text
    uploaded_doc = upload.json()
    doc_id = uploaded_doc["id"]
    assert uploaded_doc["kb_type"] == "uploaded_pdf"
    assert uploaded_doc["extracted_metadata"]["page_count"] == 2

    # 1. OpenFDA KB isolation: SpecialHospitalProtocol900 must NOT leak into kb_type='openfda'
    ask_openfda = client.post(
        "/api/chat",
        headers=admin_headers,
        json={"question": "What is the weekly intravenous dosage of SpecialHospitalProtocol900?", "kb_type": "openfda"},
    )
    assert ask_openfda.status_code == 200
    assert ask_openfda.json()["retrieval_quality"] == "insufficient"

    # 2. Scoped PDF Query: POST /api/documents/{id}/query returns exact Page 2 citation!
    pdf_query = client.post(
        f"/api/documents/{doc_id}/query",
        headers=admin_headers,
        json={"question": "What is the weekly intravenous dosage on page two?"},
    )
    assert pdf_query.status_code == 200, pdf_query.text
    pq_body = pdf_query.json()
    assert "250 mg" in pq_body["answer"]
    assert any(c["page_number"] == 2 for c in pq_body["citations"])

    # 3. User ownership isolation: a different user MUST receive 403 Forbidden on admin's private PDF
    other_login = client.post(
        "/api/auth/login",
        json={"email": "clinician.test@medirag.ai", "password": "StrongPassword2026!"},
    )
    other_headers = {"Authorization": f"Bearer {other_login.json()['access_token']}"}
    forbidden_pdf = client.post(
        f"/api/documents/{doc_id}/query",
        headers=other_headers,
        json={"question": "What is the dosage in this PDF?"},
    )
    assert forbidden_pdf.status_code == 403

    # 4. Summarize uploaded PDF
    summary = client.post(f"/api/documents/{doc_id}/summarize", headers=admin_headers, json={"language": "fr"})
    assert summary.status_code == 200
    assert "SpecialHospitalProtocol900" in summary.json()["executive_summary"]


def test_rag_evaluation_benchmark_and_admin_telemetry(
    client: TestClient,
    admin_headers: Dict[str, str],
) -> None:
    eval_run = client.post("/api/evaluation/run?k=5", headers=admin_headers)
    assert eval_run.status_code == 200, eval_run.text
    ev = eval_run.json()
    assert ev["k"] == 5
    assert ev["total_questions"] == 12
    assert 0.80 <= ev["precision_at_k"] <= 1.0
    assert 0.80 <= ev["recall_at_k"] <= 1.0
    assert 0.75 <= ev["mrr"] <= 1.0
    assert 0.80 <= ev["answer_faithfulness"] <= 1.0
    assert 0.80 <= ev["answer_relevance"] <= 1.0
    assert 0.80 <= ev["citation_correctness"] <= 1.0

    # Admin error logging & resolution
    bad_upload = client.post(
        "/api/documents/upload",
        headers=admin_headers,
        files={"file": ("corrupt_empty.txt", b"   ", "text/plain")},
    )
    assert bad_upload.status_code == 400

    stats = client.get("/api/admin/stats", headers=admin_headers)
    assert stats.status_code == 200
    assert stats.json()["total_medications"] >= 200

    errors = client.get("/api/admin/errors", headers=admin_headers)
    assert errors.status_code == 200 and len(errors.json()) >= 1
    err_id = errors.json()[0]["id"]
    resolve = client.patch(f"/api/admin/errors/{err_id}/resolve", headers=admin_headers)
    assert resolve.status_code == 200 and resolve.json()["resolved"] is True
