"""End-to-end API integration tests for PharmaRAG AI."""

from typing import Dict
from fastapi.testclient import TestClient
from app.safety.guardrails import INSUFFICIENT_INFO_CANONICAL


def test_health_endpoint(client: TestClient) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "healthy"


def test_user_registration_login_and_rbac(client: TestClient) -> None:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "clinician.test@pharmarag.ai",
            "password": "StrongPassword2026!",
            "full_name": "Dr. Youssef Alami",
            "preferred_language": "fr",
        },
    )
    assert reg.status_code == 201, reg.text
    token = reg.json()["access_token"]
    user_headers = {"Authorization": f"Bearer {token}"}

    me = client.get("/api/v1/auth/me", headers=user_headers)
    assert me.status_code == 200
    assert me.json()["email"] == "clinician.test@pharmarag.ai"

    # Standard user cannot access admin dashboard stats
    forbidden = client.get("/api/v1/admin/stats", headers=user_headers)
    assert forbidden.status_code == 403


def test_medication_search_details_and_comparison(client: TestClient) -> None:
    # Search by brand name
    res_brand = client.get("/api/v1/medications", params={"q": "Doliprane"})
    assert res_brand.status_code == 200
    assert len(res_brand.json()) >= 1
    doliprane_id = res_brand.json()[0]["id"]

    # Search by active ingredient
    res_ing = client.get("/api/v1/medications", params={"q": "Ibuprofen"})
    assert res_ing.status_code == 200
    assert len(res_ing.json()) >= 1
    advil_id = res_ing.json()[0]["id"]

    # Detail view
    detail = client.get(f"/api/v1/medications/{doliprane_id}")
    assert detail.status_code == 200
    assert detail.json()["primary_source_authority"] == "ANSM"
    assert len(detail.json()["documents"]) >= 1

    # Compare two medications
    comp = client.post(
        "/api/v1/medications/compare",
        json={"medication_ids": [doliprane_id, advil_id], "language": "en"},
    )
    assert comp.status_code == 200
    comp_data = comp.json()
    assert len(comp_data["matrix"]) >= 6
    assert len(comp_data["citations"]) >= 2
    assert "Medical Disclaimer" in comp_data["disclaimer"]


def test_document_upload_summarization_and_rag_chat(
    client: TestClient,
    admin_headers: Dict[str, str],
) -> None:
    leaflet_content = """Brand Name: LoratadineClaritin
Generic Name: Loratadine
Active Ingredients: Loratadine

Indications
Symptomatic treatment of allergic rhinitis and chronic idiopathic urticaria in adults and children over 6 years.

Posology & Dosage
Documented adult posology: 10 mg once daily orally (one 10 mg tablet per 24 hours). In severe hepatic impairment, administer 10 mg every second day.

Contraindications
Hypersensitivity to Loratadine or any excipient listed in the official leaflet.

Side Effects
Common adverse reactions include somnolence (drowsiness), headache, increased appetite, and insomnia.
"""
    upload = client.post(
        "/api/v1/documents/upload",
        headers=admin_headers,
        files={"file": ("EMA_Loratadine_10mg.txt", leaflet_content.encode("utf-8"), "text/plain")},
        data={
            "title": "Claritin (Loratadine 10 mg) — EMA Official Leaflet",
            "source_authority": "EMA",
            "publication_date": "2025-05-01",
            "version": "EMA-2025.5",
            "language": "en",
        },
    )
    assert upload.status_code == 201, upload.text
    doc_id = upload.json()["id"]
    assert upload.json()["chunk_count"] >= 2

    # Summarize uploaded document in French
    summary = client.post(
        f"/api/v1/documents/{doc_id}/summarize",
        headers=admin_headers,
        json={"language": "fr"},
    )
    assert summary.status_code == 200
    assert "Loratadine" in summary.json()["executive_summary"]
    assert len(summary.json()["citations"]) >= 1

    # Ask AI Assistant about contraindications of Amoxicillin
    ask1 = client.post(
        "/api/v1/chat/ask",
        headers=admin_headers,
        json={
            "question": "What are the contraindications of Clamoxyl (Amoxicillin)?",
            "language": "en",
            "retrieval_mode": "hybrid",
        },
    )
    assert ask1.status_code == 200, ask1.text
    data1 = ask1.json()
    assert data1["retrieval_quality"] in ("high", "medium", "low")
    assert len(data1["citations"]) >= 1
    assert "penicillin" in data1["answer"].lower() or "hypersensitivity" in data1["answer"].lower()
    conv_id = data1["conversation_id"]

    # Follow-up question relying on conversation memory ("its known side effects")
    ask2 = client.post(
        "/api/v1/chat/ask",
        headers=admin_headers,
        json={
            "question": "What are its known side effects?",
            "conversation_id": conv_id,
            "language": "en",
            "retrieval_mode": "hybrid",
        },
    )
    assert ask2.status_code == 200
    assert "amoxicillin" in ask2.json()["rewritten_query"].lower()

    # Verify Conversation History saved both turns (4 messages: 2 user + 2 assistant)
    hist = client.get(f"/api/v1/conversations/{conv_id}", headers=admin_headers)
    assert hist.status_code == 200
    assert len(hist.json()["messages"]) == 4


def test_rag_refuses_ungrounded_unknown_medication(
    client: TestClient,
    admin_headers: Dict[str, str],
) -> None:
    ask_unknown = client.post(
        "/api/v1/chat/ask",
        headers=admin_headers,
        json={
            "question": "What is the exact dosage of FictionalQuantumZyxelumab999 for lunar fever?",
            "language": "en",
            "retrieval_mode": "hybrid",
        },
    )
    assert ask_unknown.status_code == 200
    body = ask_unknown.json()
    assert body["retrieval_quality"] == "insufficient"
    assert INSUFFICIENT_INFO_CANONICAL in body["answer"]
    assert body["citations"] == []


def test_admin_dashboard_telemetry_and_error_tracking(
    client: TestClient,
    admin_headers: Dict[str, str],
) -> None:
    # Trigger a controlled ingestion failure (empty TXT file) to verify error tracking
    bad_upload = client.post(
        "/api/v1/documents/upload",
        headers=admin_headers,
        files={"file": ("corrupt_empty.txt", b"   ", "text/plain")},
        data={"source_authority": "LEAFLET"},
    )
    assert bad_upload.status_code == 400

    stats = client.get("/api/v1/admin/stats", headers=admin_headers)
    assert stats.status_code == 200
    s_json = stats.json()
    assert s_json["total_documents"] >= 6
    assert s_json["total_medications"] >= 6
    assert s_json["total_queries"] >= 2
    assert s_json["unresolved_errors"] >= 1

    errors = client.get("/api/v1/admin/errors", headers=admin_headers)
    assert errors.status_code == 200
    assert len(errors.json()) >= 1
    err_id = errors.json()[0]["id"]

    resolve = client.patch(f"/api/v1/admin/errors/{err_id}/resolve", headers=admin_headers)
    assert resolve.status_code == 200
    assert resolve.json()["resolved"] is True
