"""Tests d'intégration API 100% en français : catalogue de médicaments français, questions simples, PDF isolé par utilisateur et évaluation."""

import io
from typing import Dict
from fastapi.testclient import TestClient
from app.safety.guardrails import INSUFFICIENT_INFO_CANONICAL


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


def test_health_and_french_medicines_status(client: TestClient) -> None:
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "healthy"

    status_resp = client.get("/api/ingestion/status")
    assert status_resp.status_code == 200
    st = status_resp.json()
    assert st["total_medicines"] >= 50
    assert st["openfda_documents"] >= 50


def test_user_registration_login_and_rbac(client: TestClient) -> None:
    reg = client.post(
        "/api/auth/register",
        json={
            "email": "pharmacien.test@medirag.fr",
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
    assert me.json()["email"] == "pharmacien.test@medirag.fr"

    forbidden = client.get("/api/admin/stats", headers=user_headers)
    assert forbidden.status_code == 403


def test_french_medicines_search_details_and_comparison(client: TestClient) -> None:
    all_meds = client.get("/api/medicines")
    assert all_meds.status_code == 200
    assert len(all_meds.json()) >= 50

    res_doli = client.get("/api/medicines", params={"q": "Doliprane"})
    assert res_doli.status_code == 200 and len(res_doli.json()) >= 1
    doli_id = res_doli.json()[0]["id"]

    res_advil = client.get("/api/medicines", params={"q": "Advil"})
    assert res_advil.status_code == 200 and len(res_advil.json()) >= 1
    advil_id = res_advil.json()[0]["id"]

    detail = client.get(f"/api/medicines/{doli_id}")
    assert detail.status_code == 200
    d_json = detail.json()
    assert "BOXED WARNING" not in (d_json["warnings_precautions"] or "")
    for required_field in (
        "brand_name",
        "generic_name",
        "active_ingredients",
        "indications",
        "posology",
        "contraindications",
        "warnings_precautions",
        "side_effects",
        "interactions",
    ):
        assert required_field in d_json

    u_search = client.get("/api/search", params={"q": "Doliprane posologie", "kb_type": "openfda", "limit": 6})
    assert u_search.status_code == 200
    assert len(u_search.json()["medicines"]) >= 1
    assert len(u_search.json()["chunks"]) >= 1

    comp = client.post(
        "/api/medications/compare",
        json={"medication_ids": [doli_id, advil_id], "language": "fr"},
    )
    assert comp.status_code == 200
    comp_data = comp.json()
    dim_names = [row["dimension"] for row in comp_data["matrix"]]
    assert "Principe actif" in dim_names
    assert "Posologie habituelle" in dim_names
    assert "OpenFDA" not in comp_data["ai_clinical_synthesis"]


def test_natural_french_chat_and_interaction_safety(
    client: TestClient,
    admin_headers: Dict[str, str],
) -> None:
    chat_fr = client.post(
        "/api/chat",
        headers=admin_headers,
        json={"question": "À quoi sert le Doliprane et comment le prendre ?"},
    )
    assert chat_fr.status_code == 200, chat_fr.text
    fr_body = chat_fr.json()
    assert fr_body["language"] == "fr"
    assert "[Source 1]" not in fr_body["answer"]
    assert "Note linguistique" not in fr_body["answer"]
    assert "OPENFDA_US" not in fr_body["answer"]
    assert len(fr_body["citations"]) >= 1
    conv_id = fr_body["conversation_id"]

    follow_up = client.post(
        "/api/chat",
        headers=admin_headers,
        json={"question": "Quelles sont ses contre-indications ?", "conversation_id": conv_id},
    )
    assert follow_up.status_code == 200

    # Question hors domaine pharmaceutique
    ood = client.post(
        "/api/chat",
        headers=admin_headers,
        json={"question": "Donne-moi la recette de pizza maison"},
    )
    assert ood.status_code == 200
    assert ood.json()["retrieval_quality"] == "insufficient"
    assert INSUFFICIENT_INFO_CANONICAL in ood.json()["answer"]

    # Question d'interaction sur une association non documentée : ne jamais affirmer l'absence de risque
    ix = client.post(
        "/api/chat",
        headers=admin_headers,
        json={"question": "Y a-t-il une interaction si je prends MedicamentInconnuAlpha avec Zyrtec ?"},
    )
    assert ix.status_code == 200
    ix_body = ix.json()
    assert any(f["code"] == "DRUG_INTERACTION_WARNING" for f in ix_body["safety_flags"])
    assert "sans danger ensemble" not in ix_body["answer"].lower()


def test_multipage_pdf_upload_scoped_query_and_user_isolation_french(
    client: TestClient,
    admin_headers: Dict[str, str],
) -> None:
    pdf_bytes = build_minimal_multipage_pdf(
        [
            "Nom commercial: SpecialProtocole900\nPrincipe actif: Protocolumab\nIndications\nReserve au traitement hospitalier specialise.",
            "Posologie\nPage deux : administrer 250 mg une fois par semaine en perfusion lente.\nContre-indications\nAllergie connue a la substance active.",
        ]
    )

    upload = client.post(
        "/api/documents/upload",
        headers=admin_headers,
        files={"file": ("Notice_Protocole_900.pdf", pdf_bytes, "application/pdf")},
        data={
            "title": "Notice SpecialProtocole900",
            "source_authority": "UPLOADED_PDF",
            "language": "fr",
        },
    )
    assert upload.status_code == 201, upload.text
    uploaded_doc = upload.json()
    doc_id = uploaded_doc["id"]
    assert uploaded_doc["kb_type"] == "uploaded_pdf"
    assert uploaded_doc["extracted_metadata"]["page_count"] == 2

    # Isolation : SpecialProtocole900 ne doit pas apparaître dans les notices générales
    ask_general = client.post(
        "/api/chat",
        headers=admin_headers,
        json={"question": "Quelle est la posologie hebdomadaire de SpecialProtocole900 ?", "kb_type": "openfda"},
    )
    assert ask_general.status_code == 200
    assert ask_general.json()["retrieval_quality"] == "insufficient"

    # Interrogation ciblée du PDF : renvoie la page 2
    pdf_query = client.post(
        f"/api/documents/{doc_id}/query",
        headers=admin_headers,
        json={"question": "Quelle est la posologie indiquée à la page deux ?"},
    )
    assert pdf_query.status_code == 200, pdf_query.text
    pq_body = pdf_query.json()
    assert "250 mg" in pq_body["answer"]
    assert any(c["page_number"] == 2 for c in pq_body["citations"])

    # Isolation entre utilisateurs : un autre compte reçoit 403
    other_login = client.post(
        "/api/auth/login",
        json={"email": "pharmacien.test@medirag.fr", "password": "StrongPassword2026!"},
    )
    other_headers = {"Authorization": f"Bearer {other_login.json()['access_token']}"}
    forbidden_pdf = client.post(
        f"/api/documents/{doc_id}/query",
        headers=other_headers,
        json={"question": "Quelle est la dose dans ce PDF ?"},
    )
    assert forbidden_pdf.status_code == 403

    summary = client.post(f"/api/documents/{doc_id}/summarize", headers=admin_headers, json={"language": "fr"})
    assert summary.status_code == 200
    assert "SpecialProtocole900" in summary.json()["executive_summary"]


def test_french_evaluation_benchmark_and_admin_errors(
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

    bad_upload = client.post(
        "/api/documents/upload",
        headers=admin_headers,
        files={"file": ("fichier_vide.txt", b"   ", "text/plain")},
    )
    assert bad_upload.status_code == 400

    errors = client.get("/api/admin/errors", headers=admin_headers)
    assert errors.status_code == 200 and len(errors.json()) >= 1
    err_id = errors.json()[0]["id"]
    resolve = client.patch(f"/api/admin/errors/{err_id}/resolve", headers=admin_headers)
    assert resolve.status_code == 200 and resolve.json()["resolved"] is True
