# PharmaRAG AI — Intelligent Medication & Pharmaceutical Knowledge Platform

**PharmaRAG AI** is a modern, production-oriented pharmaceutical knowledge platform powered by **Hybrid Retrieval-Augmented Generation (RAG)** (`PostgreSQL + pgvector` + `BM25` + `Cross-Encoder Reranking`) and multi-layered **Clinical Medical Safety Guardrails**.

It enables clinicians, pharmacists, researchers, and informed users to search official medication monographs, upload pharmaceutical leaflets (`PDF`, `DOCX`, `TXT`), compare medications side-by-side, summarize official documents, and ask natural-language questions in **English (`en`)**, **French (`fr`)**, and **Arabic (`ar` with RTL)** — with **strict source attribution** and **zero medical hallucinations**.

---

## Key Capabilities

### 1. Complete Hybrid RAG Pipeline
- **Multi-Format Document Ingestion**: Upload `PDF`, `DOCX`, and `TXT` medication leaflets; automatic typography cleaning, clinical section segmentation (*Indications, Posology & Dosage, Contraindications, Warnings & Precautions, Drug Interactions, Side Effects*), and structured entity extraction (brand name, generic INN, active ingredients, attested dosages).
- **Contextual Retrieval & Intelligent Chunking**: Section-aware `RecursiveCharacterTextSplitter` prepending document origin, regulatory authority, publication date, version, and section context to every vector chunk.
- **Hybrid Search + Metadata Filtering**: Combines dense `pgvector` cosine similarity (`384-d` multilingual Sentence-Transformers embeddings) and sparse `BM25Okapi` keyword retrieval via **Reciprocal Rank Fusion (RRF)**, filterable by regulatory authority, medication, or document.
- **Cross-Encoder Reranking & Confidence Calibration**: Re-scores candidate chunks with entity-strict anti-contamination checks so a query for an unindexed medication never leaks another medication's leaflet.
- **Conversation Memory & Query Rewriting**: Resolves pronouns across multi-turn chats (*"What are its contraindications?"*) and expands trilingual clinical synonyms (`EN` / `FR` / `AR`).

### 2. Multi-Layer Medical Safety System
- **Zero-Hallucination Enforcement**: When indexed sources do not reliably answer a query, the assistant explicitly states:
  > `"I don't have enough reliable information to answer this question."`
- **Post-Generation Dosage Grounding Verifier**: Cross-checks every numeric dosage expression (`mg`, `g`, `mcg`, `ml`, `IU`) in generated output against the retrieved source chunks and strips unverified dosage claims.
- **Emergency Triage Detector (`EN` / `FR` / `AR`)**: Detects overdose, anaphylaxis, severe respiratory distress, chest pain, or poisoning and immediately prepends urgent emergency medical directives (`15` SAMU / `112` Europe / `911` US / Poison Control).
- **Treatment Modification Guardrail**: Refuses requests to start, stop, prescribe, or alter medication dosages, directing users to a licensed physician or pharmacist.
- **High-Risk Drug Interaction Detector**: Alerts users to documented severe interactions (e.g., NSAIDs + oral anticoagulants, Omeprazole + Clopidogrel, Metformin + iodinated contrast, Statins + CYP3A4 inhibitors).

### 3. Ten Complete SaaS Modules
1. **Landing Page (`/`)** — Architecture overview, RAG pipeline stages, and recognized regulatory authorities.
2. **Login & Registration (`/auth`)** — JWT authentication, RBAC roles (`user`, `pharmacist`, `admin`), plus 1-click evaluation accounts.
3. **AI Assistant (`/assistant`)** — Markdown chat, retrieval mode selector (`Hybrid` / `Semantic` / `Keyword`), authority filter, confidence score badges, safety banners, and expandable `[Source N]` citations.
4. **Medication Search (`/medications`)** — Search by brand name, generic name, or active ingredient with authority filters.
5. **Medication Details (`/medications/:id`)** — Structured clinical monograph and linked official leaflets.
6. **Document Upload (`/upload`)** — Drag-and-drop `PDF`/`DOCX`/`TXT` ingestion with live extracted entity preview.
7. **Document Summarization (`/summarize`)** — Trilingual executive summaries and structured JSON extractions.
8. **Medication Comparison (`/compare`)** — Side-by-side matrix comparing 2–3 medications with cross-interaction alerts.
9. **Conversation History (`/history`)** — Searchable saved discussions with 1-click context continuation.
10. **Admin Dashboard (`/admin`)** — Recharts analytics (confidence & latency trends, authority breakdown), RAG query monitor, user role management, and ingestion error tracking.

---

## Recognized Data Sources Supported
Every document records its **origin authority**, **publication date**, and **version**:
- **ANSM** (Agence Nationale de Sécurité du Médicament — France)
- **EMA** (European Medicines Agency — SmPC)
- **FDA** (U.S. Food & Drug Administration — SPL)
- **WHO** (World Health Organization Essential Medicines)
- **MOROCCO_MOH** (Moroccan Ministry of Health — Direction du Médicament et de la Pharmacie DMP)
- **LEAFLET** (Uploaded Official Medication Leaflets)

---

## Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React 18, TypeScript, Vite, Tailwind CSS (Light & Dark Mode + RTL), Lucide React, Recharts |
| **Backend** | Python 3.11+, FastAPI, SQLAlchemy 2.0, Pydantic v2, PyJWT, Bcrypt |
| **AI & RAG** | LangChain, Sentence-Transformers (Embeddings + CrossEncoder Reranker), `rank-bm25`, `pypdf`, `python-docx` |
| **Database & Cache** | PostgreSQL 16 + `pgvector` (`vector(384)`), Redis 7 (with transparent in-memory TTL fallback) |
| **Infrastructure** | Docker, Docker Compose, Nginx reverse proxy, Pytest + HTTPX |

---

## Project Structure

```text
PharmaRAG AI/
├── backend/
│   ├── app/
│   │   ├── api/            # FastAPI dependencies & REST routes (auth, medications, documents, chat, admin)
│   │   ├── core/           # Config (.env), SQLAlchemy + pgvector DB, Redis cache, JWT security, logging
│   │   ├── models/         # ORM tables + dialect-adaptive EmbeddingVector(384)
│   │   ├── rag/            # Extractor, Chunker, Embeddings, Query Rewriter, Hybrid Retriever, Reranker, Generator
│   │   ├── safety/         # Emergency triage, treatment blocker, interaction rules, dosage grounding verifier
│   │   ├── schemas/        # Strict Pydantic v2 request/response contracts
│   │   ├── services/       # Official seed monographs & default user bootstrap
│   │   └── main.py         # FastAPI entrypoint
│   ├── tests/              # Unit & end-to-end API integration test suites
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api/            # Typed REST API client
│   │   ├── components/     # Layout, Sidebar, MarkdownRenderer, CitationList, DisclaimerBanner
│   │   ├── context/        # Auth, Dark Mode, Trilingual (EN/FR/AR), and Comparison state
│   │   ├── pages/          # All 10 SaaS application pages
│   │   └── types/          # TypeScript interfaces
│   ├── Dockerfile
│   └── nginx.conf
├── docs/
│   └── ARCHITECTURE.md
├── .env.example
├── docker-compose.yml
└── README.md
```

---

## Quickstart Guide

### Option 1: Full Production Stack with Docker Compose (Recommended)

1. Copy `.env.example` to `.env` and set a strong `JWT_SECRET_KEY` (and optional `LLM_API_KEY` if connecting OpenAI / Gemini / Ollama; leave empty to use the built-in deterministic Grounded Pharmaceutical Synthesis Engine):
   ```bash
   cp .env.example .env
   ```
2. Build and start PostgreSQL (`pgvector`), Redis, FastAPI Backend, and React/Nginx Frontend:
   ```bash
   docker compose up --build -d
   ```
3. Access the platform:
   - **Web Application**: http://localhost:3000
   - **Interactive OpenAPI / Swagger Docs**: http://localhost:8000/docs
   - **Health Check**: http://localhost:8000/health

---

### Option 2: Local Development (Without Docker)

The backend automatically supports local SQLite + in-memory TTL caching when PostgreSQL/Redis are not running locally.

#### 1. Start the Backend (`http://localhost:8000`)
```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# Linux / macOS:
# source .venv/bin/activate

pip install -r backend/requirements.txt
cd backend
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

#### 2. Start the Frontend (`http://localhost:5173`)
```bash
cd frontend
npm install
npm run dev
```

---

## Default Evaluation Accounts (Seeded Automatically)

- **Administrator Account** (Full access including Admin Dashboard):
  - Email: `admin@pharmarag.ai`
  - Password: `PharmaAdmin2026!` *(or value of `INITIAL_ADMIN_PASSWORD` in `.env`)*
- **Pharmacist Demo Account**:
  - Email: `pharmacist@pharmarag.ai`
  - Password: `PharmaDemo2026!`

---

## Running Unit & Integration Tests

```bash
pytest backend/tests -v
```

---

## Medical Disclaimer

PharmaRAG AI is an informational clinical documentation platform grounded strictly in indexed pharmaceutical leaflets. It does **not** provide medical diagnoses, prescriptions, or personalized treatment advice, and never replaces consultation with a qualified physician or pharmacist.
