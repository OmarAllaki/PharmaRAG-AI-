-- =============================================================================
-- MediRAG — PostgreSQL 16 + pgvector Complete Schema Migration (001)
-- Covers all 9 core entities + processing_errors audit table
-- =============================================================================

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS users (
    id VARCHAR(36) PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    hashed_password VARCHAR(255) NOT NULL,
    full_name VARCHAR(255) NOT NULL,
    role VARCHAR(32) NOT NULL DEFAULT 'user',
    preferred_language VARCHAR(8) NOT NULL DEFAULT 'en',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_users_email ON users (email);

CREATE TABLE IF NOT EXISTS medications (
    id VARCHAR(36) PRIMARY KEY,
    openfda_set_id VARCHAR(128),
    openfda_id VARCHAR(128),
    brand_name VARCHAR(255) NOT NULL,
    generic_name VARCHAR(255) NOT NULL,
    active_ingredients JSONB NOT NULL DEFAULT '[]'::jsonb,
    therapeutic_class VARCHAR(255) DEFAULT 'General Medicine',
    dosage_forms VARCHAR(255) DEFAULT 'Oral tablet / capsule',
    purpose TEXT DEFAULT '',
    indications TEXT DEFAULT '',
    posology TEXT DEFAULT '',
    contraindications TEXT DEFAULT '',
    warnings_precautions TEXT DEFAULT '',
    interactions TEXT DEFAULT '',
    side_effects TEXT DEFAULT '',
    clinical_pharmacology TEXT DEFAULT '',
    pregnancy TEXT DEFAULT '',
    overdosage TEXT DEFAULT '',
    product_identifiers JSONB NOT NULL DEFAULT '{}'::jsonb,
    source_url VARCHAR(512),
    image_url VARCHAR(512),
    retrieved_at VARCHAR(64),
    primary_source_authority VARCHAR(64) DEFAULT 'OPENFDA_US',
    language VARCHAR(8) DEFAULT 'en',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_medications_openfda_set_id ON medications (openfda_set_id);
CREATE INDEX IF NOT EXISTS ix_medications_brand_name ON medications (brand_name);
CREATE INDEX IF NOT EXISTS ix_medications_generic_name ON medications (generic_name);

CREATE TABLE IF NOT EXISTS documents (
    id VARCHAR(36) PRIMARY KEY,
    filename VARCHAR(255) NOT NULL,
    file_type VARCHAR(16) NOT NULL,
    title VARCHAR(512) NOT NULL,
    kb_type VARCHAR(32) NOT NULL DEFAULT 'openfda',
    source_authority VARCHAR(64) DEFAULT 'OPENFDA_US',
    source_url VARCHAR(512),
    publication_date VARCHAR(32) DEFAULT '2025-01-01',
    version VARCHAR(64) DEFAULT 'v1.0',
    language VARCHAR(8) DEFAULT 'en',
    status VARCHAR(32) DEFAULT 'indexed',
    chunk_count INTEGER DEFAULT 0,
    raw_text TEXT DEFAULT '',
    extracted_metadata JSONB DEFAULT '{}'::jsonb,
    summary_cache TEXT,
    medication_id VARCHAR(36) REFERENCES medications(id) ON DELETE SET NULL,
    uploaded_by VARCHAR(36) REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_documents_kb_type ON documents (kb_type);
CREATE INDEX IF NOT EXISTS ix_documents_source_authority ON documents (source_authority);

CREATE TABLE IF NOT EXISTS document_chunks (
    id VARCHAR(36) PRIMARY KEY,
    document_id VARCHAR(36) NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    medication_id VARCHAR(36) REFERENCES medications(id) ON DELETE SET NULL,
    chunk_index INTEGER NOT NULL,
    section_title VARCHAR(255) DEFAULT 'General Information',
    page_number INTEGER DEFAULT 1,
    content TEXT NOT NULL,
    contextualized_content TEXT NOT NULL,
    embedding vector(384),
    metadata_json JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_document_chunks_document_id ON document_chunks (document_id);
CREATE INDEX IF NOT EXISTS ix_document_chunks_medication_id ON document_chunks (medication_id);
CREATE INDEX IF NOT EXISTS ix_document_chunks_embedding_hnsw
    ON document_chunks USING hnsw (embedding vector_cosine_ops);

CREATE TABLE IF NOT EXISTS uploaded_files (
    id VARCHAR(36) PRIMARY KEY,
    user_id VARCHAR(36) REFERENCES users(id) ON DELETE CASCADE,
    session_id VARCHAR(128),
    document_id VARCHAR(36) NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    original_filename VARCHAR(255) NOT NULL,
    file_size_bytes INTEGER NOT NULL DEFAULT 0,
    page_count INTEGER NOT NULL DEFAULT 1,
    sha256_hash VARCHAR(64),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_uploaded_files_user_id ON uploaded_files (user_id);
CREATE INDEX IF NOT EXISTS ix_uploaded_files_session_id ON uploaded_files (session_id);
CREATE INDEX IF NOT EXISTS ix_uploaded_files_document_id ON uploaded_files (document_id);

CREATE TABLE IF NOT EXISTS source_metadata (
    id VARCHAR(36) PRIMARY KEY,
    document_id VARCHAR(36) NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    source_name VARCHAR(64) NOT NULL DEFAULT 'OpenFDA',
    source_url VARCHAR(512),
    original_language VARCHAR(8) NOT NULL DEFAULT 'en',
    regulatory_jurisdiction VARCHAR(64) NOT NULL DEFAULT 'US_FDA',
    retrieval_metadata JSONB DEFAULT '{}'::jsonb,
    ingested_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_source_metadata_document_id ON source_metadata (document_id);
CREATE INDEX IF NOT EXISTS ix_source_metadata_source_name ON source_metadata (source_name);

CREATE TABLE IF NOT EXISTS conversations (
    id VARCHAR(36) PRIMARY KEY,
    user_id VARCHAR(36) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title VARCHAR(255) NOT NULL,
    language VARCHAR(8) DEFAULT 'en',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_conversations_user_id ON conversations (user_id);

CREATE TABLE IF NOT EXISTS messages (
    id VARCHAR(36) PRIMARY KEY,
    conversation_id VARCHAR(36) NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    role VARCHAR(16) NOT NULL,
    content TEXT NOT NULL,
    confidence_score DOUBLE PRECISION,
    retrieval_quality VARCHAR(32),
    citations JSONB DEFAULT '[]'::jsonb,
    safety_flags JSONB DEFAULT '[]'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_messages_conversation_id ON messages (conversation_id);

CREATE TABLE IF NOT EXISTS rag_query_logs (
    id VARCHAR(36) PRIMARY KEY,
    user_id VARCHAR(36),
    original_query TEXT NOT NULL,
    rewritten_query TEXT NOT NULL,
    retrieval_mode VARCHAR(32) DEFAULT 'hybrid',
    language VARCHAR(8) DEFAULT 'en',
    retrieved_chunks_count INTEGER DEFAULT 0,
    top_semantic_score DOUBLE PRECISION DEFAULT 0.0,
    top_bm25_score DOUBLE PRECISION DEFAULT 0.0,
    top_rerank_score DOUBLE PRECISION DEFAULT 0.0,
    confidence_score DOUBLE PRECISION DEFAULT 0.0,
    latency_ms DOUBLE PRECISION DEFAULT 0.0,
    cache_hit BOOLEAN DEFAULT FALSE,
    safety_flags JSONB DEFAULT '[]'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS processing_errors (
    id VARCHAR(36) PRIMARY KEY,
    document_id VARCHAR(36),
    filename VARCHAR(255) NOT NULL,
    stage VARCHAR(64) NOT NULL,
    error_message TEXT NOT NULL,
    resolved BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
