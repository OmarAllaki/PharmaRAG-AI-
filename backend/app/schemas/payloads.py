"""Pydantic v2 structured schemas for MediRAG REST API requests and responses."""

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, EmailStr, Field


# ==============================================================================
# Authentication Schemas
# ==============================================================================
class UserRegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str = Field(..., min_length=2, max_length=120)
    preferred_language: Literal["en", "fr", "ar"] = "en"


class UserLoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserResponse(BaseModel):
    id: str
    email: str
    full_name: str
    role: str
    preferred_language: str
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


# ==============================================================================
# Source Citations & Medical Safety Schemas
# ==============================================================================
class SourceCitation(BaseModel):
    chunk_id: str
    document_id: str
    document_title: str
    source_authority: str
    source_url: Optional[str] = None
    original_language: str = "en"
    publication_date: str
    version: str
    section_title: str
    page_number: int
    excerpt: str
    semantic_score: float = 0.0
    bm25_score: float = 0.0
    rerank_score: float = 0.0


class SafetyFlag(BaseModel):
    code: Literal[
        "EMERGENCY_ALERT",
        "TREATMENT_MODIFICATION_BLOCKED",
        "DRUG_INTERACTION_WARNING",
        "INSUFFICIENT_EVIDENCE",
        "UNVERIFIED_DOSAGE_FILTERED",
    ]
    severity: Literal["critical", "high", "warning", "info"]
    message: str


# ==============================================================================
# Medications & Comparison Schemas
# ==============================================================================
class DocumentBrief(BaseModel):
    id: str
    title: str
    filename: str
    file_type: str
    kb_type: str = "openfda"
    source_authority: str
    source_url: Optional[str] = None
    publication_date: str
    version: str
    language: str
    status: str
    chunk_count: int
    created_at: datetime

    model_config = {"from_attributes": True}


class MedicationResponse(BaseModel):
    id: str
    openfda_set_id: Optional[str] = None
    openfda_id: Optional[str] = None
    brand_name: str
    generic_name: str
    active_ingredients: List[str]
    therapeutic_class: str
    dosage_forms: str
    purpose: str = ""
    indications: str
    posology: str
    contraindications: str
    warnings_precautions: str
    interactions: str
    side_effects: str
    clinical_pharmacology: str = ""
    pregnancy: str = ""
    overdosage: str = ""
    product_identifiers: Dict[str, Any] = {}
    source_url: Optional[str] = None
    image_url: Optional[str] = None
    retrieved_at: Optional[str] = None
    primary_source_authority: str
    language: str
    updated_at: datetime
    documents: List[DocumentBrief] = []

    model_config = {"from_attributes": True}


class MedicationCompareRequest(BaseModel):
    medication_ids: List[str] = Field(..., min_length=2, max_length=3)
    language: Literal["en", "fr", "ar"] = "en"


class ComparisonDimension(BaseModel):
    dimension: str
    values: Dict[str, str]


class MedicationCompareResponse(BaseModel):
    medications: List[MedicationResponse]
    matrix: List[ComparisonDimension]
    missing_fields: Dict[str, List[str]] = {}
    ai_clinical_synthesis: str
    interaction_alert: Optional[str] = None
    safety_flags: List[SafetyFlag] = []
    citations: List[SourceCitation] = []
    disclaimer: str


# ==============================================================================
# Documents, Uploaded Files & Scoped Query Schemas
# ==============================================================================
class ExtractedMedicationEntity(BaseModel):
    brand_name: str = ""
    generic_name: str = ""
    active_ingredients: List[str] = []
    dosages: List[str] = []
    purpose: str = ""
    indications: str = ""
    contraindications: str = ""
    warnings_precautions: str = ""
    interactions: str = ""
    side_effects: str = ""
    clinical_pharmacology: str = ""
    pregnancy: str = ""
    overdosage: str = ""


class UploadedFileResponse(BaseModel):
    id: str
    user_id: Optional[str] = None
    session_id: Optional[str] = None
    document_id: str
    original_filename: str
    file_size_bytes: int
    page_count: int
    sha256_hash: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class DocumentDetailResponse(BaseModel):
    id: str
    filename: str
    file_type: str
    title: str
    kb_type: str = "openfda"
    source_authority: str
    source_url: Optional[str] = None
    publication_date: str
    version: str
    language: str
    status: str
    chunk_count: int
    extracted_metadata: Dict[str, Any] = {}
    medication_id: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class DocumentQueryRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=2500)
    language: Optional[Literal["en", "fr", "ar"]] = None
    retrieval_mode: Literal["hybrid", "semantic", "keyword"] = "hybrid"


class DocumentSummarizeRequest(BaseModel):
    language: Literal["en", "fr", "ar"] = "en"


class DocumentSummaryResponse(BaseModel):
    document_id: str
    document_title: str
    source_authority: str
    publication_date: str
    version: str
    language: str
    executive_summary: str
    structured_extraction: ExtractedMedicationEntity
    key_sections: Dict[str, str]
    citations: List[SourceCitation]
    disclaimer: str


# ==============================================================================
# RAG Chat & Conversation History Schemas
# ==============================================================================
class ChatAskRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=2500)
    conversation_id: Optional[str] = None
    language: Optional[Literal["en", "fr", "ar"]] = None
    retrieval_mode: Literal["hybrid", "semantic", "keyword"] = "hybrid"
    kb_type: Literal["openfda", "uploaded_pdf", "all"] = "openfda"
    section_filter: Optional[str] = None
    source_authority: Optional[str] = None
    document_id: Optional[str] = None
    medication_id: Optional[str] = None


class ChatAskResponse(BaseModel):
    conversation_id: str
    message_id: str
    question: str
    rewritten_query: str
    answer: str
    language: str
    detected_language: Optional[str] = None
    original_source_language: str = "en"
    confidence_score: float
    retrieval_quality: Literal["high", "medium", "low", "insufficient"]
    retrieval_mode: str
    citations: List[SourceCitation]
    safety_flags: List[SafetyFlag]
    missing_information_notice: Optional[str] = None
    follow_up_suggestions: List[str] = []
    pipeline_trace: Dict[str, Any] = {}
    disclaimer: str
    latency_ms: float
    cache_hit: bool = False


class MessageResponse(BaseModel):
    id: str
    role: str
    content: str
    confidence_score: Optional[float] = None
    retrieval_quality: Optional[str] = None
    citations: List[Dict[str, Any]] = []
    safety_flags: List[Dict[str, Any]] = []
    created_at: datetime

    model_config = {"from_attributes": True}


class ConversationSummaryResponse(BaseModel):
    id: str
    title: str
    language: str
    message_count: int
    last_message_preview: str
    created_at: datetime
    updated_at: datetime


class ConversationDetailResponse(BaseModel):
    id: str
    title: str
    language: str
    created_at: datetime
    updated_at: datetime
    messages: List[MessageResponse]


# ==============================================================================
# OpenFDA Live Ingestion & RAG Evaluation Schemas
# ==============================================================================
class OpenFDASyncRequest(BaseModel):
    query: Optional[str] = None
    limit: int = Field(default=10, ge=1, le=100)
    skip: int = Field(default=0, ge=0, le=5000)


class OpenFDASyncResponse(BaseModel):
    fetched_count: int
    indexed_count: int
    skipped_count: int
    medications: List[str] = []
    source_api: str = "https://api.fda.gov/drug/label.json"
    retrieved_at: str


class EvaluationItemResult(BaseModel):
    id: str
    question: str
    target_drug: str
    expected_section: str
    precision_at_k: float
    recall_at_k: float
    reciprocal_rank: float
    faithfulness: float
    answer_relevance: float = 1.0
    citation_correct: bool
    latency_ms: float
    answer_preview: str


class EvaluationBenchmarkResponse(BaseModel):
    k: int
    total_questions: int
    precision_at_k: float
    recall_at_k: float
    mrr: float
    answer_faithfulness: float
    answer_relevance: float = 1.0
    citation_correctness: float
    avg_latency_ms: float
    embedding_model: str
    reranker_model: str
    evaluated_at: str
    results: List[EvaluationItemResult] = []


# ==============================================================================
# Admin Dashboard Schemas
# ==============================================================================
class AdminUserUpdateRequest(BaseModel):
    role: Optional[Literal["user", "pharmacist", "admin"]] = None
    is_active: Optional[bool] = None


class AdminDashboardStats(BaseModel):
    total_documents: int
    total_chunks: int
    total_medications: int
    total_users: int
    total_queries: int
    unresolved_errors: int
    avg_latency_ms: float
    avg_confidence_score: float
    cache_hit_rate: float
    cache_backend: str
    queries_by_quality: List[Dict[str, Any]]
    documents_by_authority: List[Dict[str, Any]]
    recent_latency_trend: List[Dict[str, Any]]
    safety_triggers_breakdown: List[Dict[str, Any]]
