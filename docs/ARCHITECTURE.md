# MediRAG — System Architecture, Database Schema & RAG Pipeline Specification

This technical specification documents the software architecture, 9-entity relational + `pgvector` schema, OpenFDA/DailyMed/PDF ingestion pipelines, multilingual hybrid retrieval & cross-encoder reranking engine, Ollama `llama3` integration, and quantitative evaluation framework of **MediRAG**.

---

## 1. Layered System Architecture

```mermaid
flowchart TD
    subgraph Client["Frontend Layer (React 18 + TypeScript + Tailwind + Axios)"]
        UI9["9 MediRAG Pages: Landing, Auth, Dashboard, AI Chat, Medicines, Medicine Details, PDF Documents, History, Settings"]
    end

    subgraph API["FastAPI REST Layer (/api & /api/v1)"]
        R_CHAT["POST /api/chat"]
        R_MED["GET /api/medicines & /api/medicines/{id}"]
        R_SRCH["GET /api/search"]
        R_DOC["POST /api/documents/upload | /{id}/query | /{id}/summarize"]
        R_ING["POST /api/ingestion/start & GET /api/ingestion/status"]
        R_EVAL["POST /api/evaluation/run"]
    end

    subgraph CoreAI["Multilingual RAG & Safety Pipeline"]
        LD["Language Auto-Detector (FR / EN / AR) & Out-of-Domain Guard"]
        SAFE["Medical Safety Guardrails & Interaction-Uncertainty Triage"]
        QR["Contextual Query Rewriter (Conversation Memory)"]
        HYB["Hybrid Retriever: Dense Vector Cosine + BM25 Okapi"]
        RER["Cross-Encoder Reranker (BAAI/bge-reranker-v2-m3)"]
        GEN["LLM Generator: Ollama (llama3) + Grounded Extractive Fallback"]
        DOS["Post-Generation Numeric Dosage Verifier"]
    end

    subgraph DataLayer["Ingestion, Vector & Relational Persistence"]
        OFDA["OpenFDAClient (220+ US FDA SPL Labels) + DailyMed/RxNorm Adapter"]
        PDF["Isolated PDF Ingestor (pypdf Page-Level Chunker)"]
        EMB["Embedding Service (BAAI/bge-m3 / 384-d Clinical Vectorizer)"]
        PG[("PostgreSQL 16 + pgvector / Local SQLite (9 Core Entities)")]
    end

    UI9 <--> API
    R_CHAT --> LD --> SAFE --> QR --> HYB --> RER --> GEN --> DOS
    R_DOC --> PDF --> EMB --> PG
    R_ING --> OFDA --> EMB
    PG --> HYB
```

---

## 2. Database Schema & Migrations (9 Core Entities)

MediRAG defines its schema in SQLAlchemy 2.0 (`backend/app/models/entities.py`), exports full PostgreSQL + `pgvector` HNSW DDL in `backend/migrations/001_medirag_schema.sql`, and runs idempotent column/table upgrades automatically via `run_migrations(engine)` (`backend/app/database/migrations.py`).

```mermaid
erDiagram
    USERS ||--o{ CONVERSATIONS : owns
    USERS ||--o{ DOCUMENTS : uploads
    USERS ||--o{ UPLOADED_FILES : isolates
    MEDICATIONS ||--o{ DOCUMENTS : linked_to
    MEDICATIONS ||--o{ DOCUMENT_CHUNKS : indexed_in
    DOCUMENTS ||--o{ DOCUMENT_CHUNKS : segmented_into
    DOCUMENTS ||--o{ UPLOADED_FILES : tracked_by
    DOCUMENTS ||--o{ SOURCE_METADATA : provenance
    CONVERSATIONS ||--o{ MESSAGES : contains

    USERS {
        string id PK
        string email UK
        string hashed_password
        string full_name
        string role "user | pharmacist | admin"
        string preferred_language "fr | en | ar"
    }

    MEDICATIONS {
        string id PK
        string openfda_set_id "DailyMed SPL Set ID"
        string openfda_id "SPL Version ID"
        string brand_name
        string generic_name
        json active_ingredients
        text purpose "OTC/Rx Purpose"
        text indications "Indications & Usage"
        text posology "Dosage & Administration"
        text warnings_precautions "Boxed Warning + Warnings"
        text contraindications "Contraindications"
        text side_effects "Adverse Reactions"
        text interactions "Drug Interactions"
        text clinical_pharmacology "Mechanism & Pharmacology"
        text pregnancy "Pregnancy & Lactation"
        text overdosage "Overdosage"
        json product_identifiers "rxcui, product_ndc, unii, set_id, dailymed_url"
        string source_url
        string image_url
        string retrieved_at
    }

    DOCUMENTS {
        string id PK
        string filename
        string file_type "spl | pdf | docx | txt"
        string title
        string kb_type "openfda | uploaded_pdf"
        string source_authority
        int chunk_count
        string medication_id FK
        string uploaded_by FK
    }

    DOCUMENT_CHUNKS {
        string id PK
        string document_id FK
        string medication_id FK
        int chunk_index
        string section_title
        int page_number "Exact PDF page or SPL section order"
        text content
        text contextualized_content
        vector embedding "pgvector Vector(384)"
        json metadata_json
    }

    UPLOADED_FILES {
        string id PK
        string user_id FK "User isolation"
        string session_id "Session isolation"
        string document_id FK
        string original_filename
        int file_size_bytes
        int page_count
        string sha256_hash
    }

    SOURCE_METADATA {
        string id PK
        string document_id FK
        string source_name "OpenFDA | DailyMed | UserPDF"
        string source_url
        string original_language "en | fr | ar"
        string regulatory_jurisdiction "US_FDA | USER_UPLOAD"
        json retrieval_metadata
    }

    CONVERSATIONS {
        string id PK
        string user_id FK
        string title
        string language
    }

    MESSAGES {
        string id PK
        string conversation_id FK
        string role "user | assistant"
        text content
        float confidence_score
        json citations
        json safety_flags
    }

    RAG_QUERY_LOGS {
        string id PK
        string original_query
        string rewritten_query
        string retrieval_mode
        float top_semantic_score
        float top_bm25_score
        float top_rerank_score
        float confidence_score
        float latency_ms
    }
```

---

## 3. OpenFDA 200+ Ingestion & Extensible DailyMed / RxNorm Layer

1. **Paginated OpenFDA Ingestion (`scripts/ingest_openfda.py` & `app/ingestion/openfda_client.py`)**:
   - Queries `https://api.fda.gov/drug/label.json` using targeted clinical anchor queries + paginated bulk sweeps (`limit=100`, `skip=0..1100`) with `0.18s–0.25s` polite pacing and HTTP `429` exponential backoff.
   - Normalizes variable string/array SPL structures (`app/preprocessing/normalizer.py`), strips HTML/table border noise without altering clinical facts, and deduplicates repackaged SPL labels via `normalize_substance_key` so the 220+ indexed medicines represent genuinely distinct pharmaceutical products.
   - Persists raw samples to `data/raw/openfda_raw_batch.json`, normalized monographs to `data/processed/openfda_medicines_200.json`, and chunk/embedding statistics to `data/embeddings/index_manifest.json`.
2. **DailyMed SPL v2 & RxNorm Normalizer (`app/ingestion/dailymed_adapter.py`)**:
   - Resolves `set_id` values directly to official NLM DailyMed monographs (`https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=...`) and normalizes `openfda.rxcui` codes to NLM RxNav concept links (`product_identifiers.rxnorm_url`).
3. **User/Session-Isolated PDF Ingestion (`app/ingestion/pdf_ingestor.py`)**:
   - Extracts PDF text page-by-page via `pypdf`, preserves exact 1-based `page_number` on every `DocumentChunk`, creates an `UploadedFile` ownership row (`user_id` + `session_id` + `sha256_hash`) and a `SourceMetadata` row (`source_name="UserPDF"`, `regulatory_jurisdiction="USER_UPLOAD"`), and isolates all chunks under `kb_type="uploaded_pdf"`.

---

## 4. Multilingual Query Processing, Hybrid Retrieval & Ollama Llama 3 Generation

1. **Automatic Language Detection & Source Provenance (`app/utils/lang_detect.py`)**:
   - Detects Arabic (`ar`), French (`fr`), or English (`en`) directly from the user's question and instructs the generator to answer in that exact language.
   - Every `SourceCitation` carries `original_language` (`"en"` for US OpenFDA notices), allowing the UI to display an explicit **`Original Source: EN (US FDA)`** badge whenever an English label is explained in French or Arabic.
   - Out-of-domain queries (coding, sports, cooking, general trivia) are intercepted and declined before LLM generation.
2. **Hybrid Retrieval (`BAAI/bge-m3` + BM25) & Cross-Encoder Reranking (`BAAI/bge-reranker-v2-m3`)**:
   - Combines dense cosine similarity over contextualized 384-d vectors ($\alpha = 0.65$) with min-max normalized BM25 Okapi lexical scores ($1 - \alpha = 0.35$), scoped by `kb_type`, `medication_id`, `document_id`, `user_id`/`session_id`, and `section_filter`.
   - Re-scores candidates with cross-encoder & entity-subject alignment; if the queried medicine is absent from the KB, returns `retrieval_quality = "insufficient"` and refuses to guess.
3. **Local Ollama (`llama3`) + Deterministic Fallback (`app/generation/llm_generator.py`)**:
   - Connects to `OLLAMA_BASE_URL` (`http://localhost:11434`, default model `llama3`) with strict zero-hallucination system prompts. When the local Ollama daemon is offline, seamlessly falls back to the deterministic grounded monograph synthesizer and records the active `generation_mode` inside `pipeline_trace`.

---

## 5. Medical Safety & Interaction-Uncertainty Guarantees (`app/safety/guardrails.py`)

- **No Prescribing / Diagnosis / Treatment Changes**: Blocks requests to prescribe drugs, calculate patient-specific doses, diagnose symptoms, or start/stop prescribed regimens.
- **Interaction-Uncertainty Rule**: When a user asks about a drug-drug interaction and the retrieved OpenFDA / PDF passages do not document that specific pair, MediRAG **never** states that the combination is safe — it explicitly states that **absence of interaction data in the retrieved documents does not confirm absence of clinical risk** and recommends verification by a pharmacist or physician.
- **Numeric Dosage Grounding Check**: Strips any sentence containing a numeric dosage (`mg`, `g`, `mcg`, `ml`, `IU`) not verbatim attested in the retrieved chunks.

---

## 6. Quantitative Evaluation Metrics (`app/evaluation/` & `scripts/evaluate_rag.py`)

| Metric | Definition | Purpose |
|---|---|---|
| **Recall@K** | Fraction of benchmark queries where the ground-truth medicine & section appear in Top-$K$ | Measures retrieval completeness |
| **MRR** | $\frac{1}{\|Q\|}\sum_{q=1}^{\|Q\|} \frac{1}{\text{rank}_q}$ | Measures ranking precision of the primary relevant chunk |
| **Precision@K** | Fraction of Top-$K$ reranked chunks matching the ground-truth medicine/section | Measures retrieval signal-to-noise |
| **Faithfulness** | Factual & numeric dosage grounding ratio against retrieved chunks (`1.0` on valid refusal of unindexed traps) | Verifies zero hallucination |
| **Answer Relevance** | Intent & clinical-entity alignment between the user question and the generated explanation | Verifies directly useful answers |
