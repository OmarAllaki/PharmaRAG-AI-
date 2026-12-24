# MediRAG — AI Pharmaceutical Assistant & OpenFDA RAG Platform

**MediRAG** is a production-grade, multilingual (**French / English / Arabic**) **Pharmaceutical Retrieval-Augmented Generation (RAG)** system powered by **200+ verbatim US FDA Structured Product Labels (OpenFDA API)**, extensible **NLM DailyMed / RxNorm** identifiers, **User/Session-Isolated PDF Leaflet Analysis**, **Hybrid Dense + Lexical Retrieval (`BAAI/bge-m3` + BM25)**, **Cross-Encoder Reranking (`BAAI/bge-reranker-v2-m3`)**, **Local Ollama (`llama3`) Generation**, and **Strict Clinical Safety Guardrails**.

---

## 1. Architecture Overview

```mermaid
flowchart LR
    subgraph Sources["1. Knowledge Ingestion"]
        FDA["OpenFDA Drug Label API (200+ Real SPL Notices)"] --> NORM["12-Field SPL Normalizer & Deduplicator"]
        DM["DailyMed v2 & RxNorm RxCUI Adapter"] --> NORM
        PDF["User PDF Leaflet Upload (Per-Page pypdf)"] --> ISOL["Session-Isolated PDF Ingestor (kb_type = uploaded_pdf)"]
        NORM --> CHUNK["Compact Section-Aware Chunker (Contextual Headers)"]
        ISOL --> CHUNK
    end

    subgraph VectorDB["2. Storage & Indexing"]
        CHUNK --> EMB["Multilingual Embedder (BAAI/bge-m3 / 384-d Vectorizer)"]
        EMB --> PG[("PostgreSQL 16 + pgvector / Local SQLite")]
    end

    subgraph Engine["3. Multilingual Hybrid RAG Engine"]
        Q["User Question (Auto-Detected FR / EN / AR)"] --> LANG["Language Detector & Out-of-Domain Guard"]
        LANG --> SAFE1["Pre-Generation Safety & Interaction Triage"]
        SAFE1 --> REW["Contextual Query Rewriter"]
        REW --> VEC["Dense Cosine Search"]
        REW --> BM25["BM25 Okapi Lexical Search"]
        PG --> VEC
        PG --> BM25
        VEC --> FUSE["KB & Metadata Filter + Hybrid Score Fusion"]
        BM25 --> FUSE
        FUSE --> RERANK["Cross-Encoder Reranker (BAAI/bge-reranker-v2-m3)"]
    end

    subgraph Gen["4. Grounded Generation & Verification"]
        RERANK --> OLLAMA["Ollama (llama3) / Grounded Extractive Fallback"]
        OLLAMA --> VERIFY["Dosage Attestation & Interaction-Uncertainty Verifier"]
        VERIFY --> OUT["Cited Answer + Page/Section Provenance + Source Language Badge"]
    end
```

---

## 2. Key Features

- **200+ Verbatim US OpenFDA Drug Notices (`data/processed/openfda_medicines_200.json`)**: Real SPL monographs fetched directly from `https://api.fda.gov/drug/label.json` with pagination, polite rate-limiting, and HTTP 429 exponential backoff — zero fabricated drug text.
- **Complete 12-Field Pharmaceutical Extraction + RxNorm/DailyMed Linkage**: Extracts `brand_name`, `generic_name`, `active_ingredients`, `purpose`, `indications_and_usage`, `dosage_and_administration`, `warnings`, `contraindications`, `adverse_reactions`, `drug_interactions`, `clinical_pharmacology`, `pregnancy`, `overdosage`, and `product_identifiers` (`set_id`, `spl_id`, `rxcui`, `product_ndc`, `unii`, `dailymed_url`).
- **Sub-3-Second Batch Vector Seeding**: Bulk-embeds and indexes all 220+ medicines (~1,200 section-isolated vector chunks) on startup via SQLAlchemy `bulk_save_objects`.
- **Automatic Multilingual Detection (`FR` / `EN` / `AR` + RTL)**: Detects query language automatically and responds in French, English, or Arabic while preserving `original_language = "en"` badges on US FDA citations so translated summaries are never confused with original English regulatory text.
- **User/Session-Isolated PDF Leaflet Analysis**: Upload pharmaceutical PDFs (`POST /api/documents/upload`), summarize them (`POST /api/documents/{id}/summarize`), and query them exclusively (`POST /api/documents/{id}/query`) with exact **PDF page number citations (`Page 1`, `Page 2`, ...)**.
- **Local Ollama (`llama3`) First + Resilient Offline Fallback**: Connects automatically to local `http://localhost:11434` (`llama3`) and degrades seamlessly to a deterministic grounded monograph synthesizer if the Ollama daemon is offline.
- **Medical Safety & Interaction-Uncertainty Policy**: Never prescribes, diagnoses, recommends personalized dosages, or advises starting/stopping treatment — and **explicitly distinguishes between missing interaction records in the database and confirmed absence of clinical risk**.

---

## 3. Project Structure

```text
MediRAG/
├── backend/
│   ├── app/
│   │   ├── api/routes/          # /api & /api/v1 endpoints (chat, medicines, search, documents, ingestion, evaluation, conversations)
│   │   ├── core/                # Environment config (Ollama llama3, BGE-M3), JWT auth, Redis/memory cache
│   │   ├── database/            # SQLAlchemy session & idempotent schema migration runner (migrations.py)
│   │   ├── embeddings/          # BAAI/bge-m3 multilingual embedder + fast deterministic 384-d vectorizer
│   │   ├── evaluation/          # Ground-truth evaluation dataset & quantitative evaluator (Recall@K, MRR, Faithfulness, Answer Relevance)
│   │   ├── generation/          # Ollama (llama3) LangChain client + deterministic grounded fallback
│   │   ├── ingestion/           # OpenFDA client, DailyMed/RxNorm adapter, & user-isolated PDF ingestor
│   │   ├── models/              # All 9 SQLAlchemy ORM + pgvector entities
│   │   ├── preprocessing/       # SPL normalizer, substance deduplicator, & compact section chunker
│   │   ├── rag/                 # End-to-end RAG orchestrator & pipeline_trace telemetry
│   │   ├── reranking/           # BAAI/bge-reranker-v2-m3 cross-encoder + subject-strict clinical reranker
│   │   ├── retrieval/           # Hybrid dense + BM25 retriever with kb_type, user_id, & section filters
│   │   ├── safety/              # Emergency triage, Rx block, interaction-uncertainty notice, dosage verifier
│   │   ├── schemas/             # Pydantic v2 request/response schemas
│   │   ├── services/            # High-speed batch seeder (seed_data.py)
│   │   └── utils/               # Automatic FR/EN/AR language detector & out-of-domain query guard
│   ├── migrations/
│   │   └── 001_medirag_schema.sql # Full PostgreSQL 16 + pgvector DDL for all 9 entities
│   └── tests/                   # Comprehensive pytest suite (unit + full API integration)
├── data/
│   ├── raw/                     # Raw OpenFDA API batch payload sample (openfda_raw_batch.json)
│   ├── processed/               # 220+ normalized OpenFDA medicines (openfda_medicines_200.json)
│   └── embeddings/              # Vector chunk & model index manifest (index_manifest.json)
├── docker/
│   └── init-pgvector.sql        # Automatic pgvector extension bootstrap
├── docs/
│   └── ARCHITECTURE.md          # Detailed system architecture, 9-table ER diagram, & RAG evaluation math
├── frontend/                    # React 18 + TypeScript + Tailwind CSS + Axios (9 Linear/Vercel/ChatGPT-inspired pages)
├── scripts/
│   ├── ingest_openfda.py        # CLI paginated OpenFDA ingestion script (220+ medicines)
│   └── evaluate_rag.py          # CLI quantitative RAG benchmark runner
├── .env.example                 # Template environment variables
├── Dockerfile                   # Backend container image
└── docker-compose.yml           # Full stack: PostgreSQL+pgvector, Redis, Ollama (llama3), Backend, Frontend
```

---

## 4. Windows PowerShell Installation & Execution Guide

### Prerequisites on Windows
- **Python 3.11+**
- **Node.js 18+** & `npm`
- *(Optional)* **Ollama for Windows** (`https://ollama.com/download/windows`) for local `llama3` LLM generation
- *(Optional)* **Docker Desktop for Windows** if running via `docker compose`

### Step 1 — Configure Environment Variables
Open **Windows PowerShell** in the project root (`C:\Users\MSI\Desktop\MediRAG`):
```powershell
Copy-Item .env.example .env
```

### Step 2 — Set Up Python Virtual Environment & Backend Dependencies
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

### Step 3 — (Optional) Start Local Ollama with `llama3`
If Ollama is installed on Windows, pull and serve `llama3` in a separate PowerShell window:
```powershell
ollama pull llama3
ollama serve
```
*(Note: If Ollama is not running, MediRAG automatically uses its deterministic grounded clinical synthesizer without failing.)*

### Step 4 — (Optional) Re-Run Live OpenFDA 200+ Drug Ingestion
`data\processed\openfda_medicines_200.json` already ships with **220+ real OpenFDA drug notices**. To refresh live from `https://api.fda.gov/drug/label.json`:
```powershell
.\.venv\Scripts\python.exe scripts\ingest_openfda.py
```

### Step 5 — Launch FastAPI Backend (`http://localhost:8000`)
```powershell
Set-Location backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
- OpenAPI / Swagger Documentation: `http://localhost:8000/docs`

### Step 6 — Install & Launch React + Vite Frontend (`http://localhost:5173`)
Open a second **Windows PowerShell** terminal:
```powershell
Set-Location frontend
npm install
npm run dev -- --host 0.0.0.0 --port 5173
```
Open **`http://localhost:5173`** in your browser.

---

## 5. Docker Compose Deployment (PostgreSQL + pgvector + Redis + Ollama Llama 3)

To launch the complete containerized stack (automatically enabling `pgvector`, applying `001_medirag_schema.sql`, and pulling `llama3` in `medirag-ollama`):
```powershell
docker compose up --build -d
```

---

## 6. REST API Reference (`/api/*`)

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/chat` | Multilingual RAG chat (auto-detects `FR`/`EN`/`AR`, supports `kb_type`, `section_filter`, returns `citations`, `detected_language`, `original_source_language`, & `pipeline_trace`) |
| `GET` | `/api/medicines` | List & search 200+ indexed OpenFDA medicines by brand, generic, or active ingredient |
| `GET` | `/api/medicines/{id}` | Full 12-field OpenFDA monograph + RxNorm/DailyMed `product_identifiers` |
| `GET` | `/api/search` | Unified hybrid search across medicines and vector chunks (`?q=...&section=...&kb_type=...`) |
| `POST` | `/api/documents/upload` | Upload PDF/DOCX/TXT into user/session-isolated `uploaded_pdf` KB with per-page extraction |
| `POST` | `/api/documents/{id}/query` | Scoped RAG Q&A strictly over uploaded PDF `{id}` with exact **source page numbers** |
| `POST` | `/api/documents/{id}/summarize` | Executive clinical summary & structured entity extraction for uploaded PDF `{id}` |
| `GET` | `/api/conversations` | Retrieve user conversation history (`GET /api/conversations/{id}`, `DELETE /api/conversations/{id}`) |
| `POST` | `/api/ingestion/start` | Trigger live paginated OpenFDA API ingestion batch (`query`, `limit`, `skip`) |
| `GET` | `/api/ingestion/status` | Dataset & runtime status (`total_medicines`, `total_chunks`, `uploaded_pdfs`, `ollama_status`, models) |
| `POST` | `/api/evaluation/run` | Run quantitative RAG evaluation benchmark (`Recall@K`, `MRR`, `Faithfulness`, `Answer Relevance`) |

---

## 7. Testing & Quantitative RAG Evaluation (Windows PowerShell)

### Run Full Automated Test Suite (`pytest`)
```powershell
.\.venv\Scripts\python.exe -m pytest backend\tests -v
```

### Run Quantitative RAG Evaluation Benchmark (`Recall@K`, `MRR`, `Faithfulness`, `Answer Relevance`)
```powershell
.\.venv\Scripts\python.exe scripts\evaluate_rag.py
```

### Build Frontend Production Bundle (`TypeScript` + `Vite`)
```powershell
Set-Location frontend
npm run build
```

---

## 8. Regulatory & Medical Safety Notice (US FDA vs. Morocco)

> **Regulatory Jurisdiction Notice**: Primary pharmaceutical notices indexed in MediRAG originate from the **United States Food and Drug Administration (`OpenFDA` / `DailyMed`, original language: English)**. Drug brand names, approved indications, strengths, and dispensing regulations in the United States may differ from **Moroccan Marketing Authorizations (AMM — Direction du Médicament et de la Pharmacie, Ministère de la Santé et de la Protection Sociale du Maroc)**.
>
> **Clinical Safety Policy**: MediRAG is an informational Retrieval-Augmented Generation assistant. It **never** diagnoses medical conditions, prescribes treatments, recommends personalized dosages, advises starting or stopping medication, or claims that an unindexed drug combination is free of interaction risk. Always consult a licensed pharmacist or physician.
