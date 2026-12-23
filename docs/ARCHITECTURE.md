# PharmaRAG AI — Architecture, Database Schema, API & RAG Pipeline

## 1. Architecture Overview
PharmaRAG AI separates concerns across four layers:
1. **Presentation Layer (`frontend/`)**: React 18 + TypeScript + Tailwind CSS + Lucide React + Recharts SPA featuring 10 responsive views, Dark Mode, and trilingual support (`en`, `fr`, `ar` with automatic RTL).
2. **Application & Safety Layer (`backend/app/api`, `backend/app/safety`)**: FastAPI REST service secured with JWT RBAC (`user`, `pharmacist`, `admin`) and deterministic pre/post-generation clinical safety guardrails.
3. **Hybrid RAG & Document Intelligence Layer (`backend/app/rag`)**: PDF/DOCX/TXT ingestion, section-aware contextual chunking, multilingual Sentence-Transformers embeddings, Hybrid search (pgvector semantic cosine similarity + BM25 Reciprocal Rank Fusion), Cross-Encoder reranking, conversation-aware query rewriting, and structured JSON generation via LangChain.
4. **Data & Caching Layer (`backend/app/models`, `backend/app/core`)**: PostgreSQL 16 with `pgvector` (`vector(384)`) + Redis 7 query/embedding cache.

## 2. Database Tables
- `users`: User accounts, hashed passwords, RBAC roles, preferred language.
- `medications`: Structured medication monographs (brand/generic names, active ingredients, therapeutic class, indications, posology, contraindications, warnings, interactions, side effects, source authority).
- `documents`: Uploaded & official pharmaceutical leaflets with origin (`ANSM`, `EMA`, `FDA`, `WHO`, `MOROCCO_MOH`, `LEAFLET`), publication date, version, language, and processing status.
- `document_chunks`: Intelligent chunks with `section_title`, `page_number`, `contextualized_content`, and `embedding` (`vector(384)`).
- `conversations` & `messages`: Multi-turn chat persistence with per-message citations, confidence scores, retrieval quality, and safety flags.
- `rag_query_logs`: Telemetry for query latency, semantic/BM25/rerank scores, retrieval mode, and cache hits.
- `processing_errors`: Structured error tracking across extraction, chunking, embedding, and indexing stages.

## 3. Core API Endpoints (`/api/v1`)
- `POST /auth/register`, `POST /auth/login`, `GET /auth/me`
- `GET /medications`, `GET /medications/{id}`, `POST /medications/compare`
- `POST /documents/upload`, `GET /documents`, `GET /documents/{id}`, `POST /documents/{id}/summarize`, `DELETE /documents/{id}`
- `POST /chat/ask`, `GET /conversations`, `GET /conversations/{id}`, `DELETE /conversations/{id}`
- `GET /admin/stats`, `GET /admin/queries`, `GET /admin/errors`, `PATCH /admin/errors/{id}/resolve`, `GET /admin/users`, `PATCH /admin/users/{id}`
