export type Language = 'en' | 'fr' | 'ar';
export type RetrievalMode = 'hybrid' | 'semantic' | 'keyword';
export type KnowledgeBaseType = 'openfda' | 'uploaded_pdf' | 'all';

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: 'user' | 'pharmacist' | 'admin';
  preferred_language: Language;
  is_active: boolean;
  created_at: string;
}

export interface AuthTokenResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface SourceCitation {
  chunk_id: string;
  document_id: string;
  document_title: string;
  source_authority: string;
  publication_date: string;
  version: string;
  section_title: string;
  page_number: number;
  excerpt: string;
  semantic_score: number;
  bm25_score: number;
  rerank_score: number;
  source_url?: string | null;
  original_language?: string;
}

export interface SafetyFlag {
  code:
    | 'EMERGENCY_ALERT'
    | 'TREATMENT_MODIFICATION_BLOCKED'
    | 'DRUG_INTERACTION_WARNING'
    | 'INSUFFICIENT_EVIDENCE'
    | 'UNVERIFIED_DOSAGE_FILTERED'
    | string;
  severity: 'critical' | 'high' | 'warning' | 'info';
  message: string;
}

export interface DocumentBrief {
  id: string;
  title: string;
  filename: string;
  file_type: string;
  source_authority: string;
  publication_date: string;
  version: string;
  language: string;
  status: string;
  chunk_count: number;
  kb_type?: string;
  source_url?: string | null;
  page_count?: number;
  created_at: string;
}

export interface DocumentDetail extends DocumentBrief {
  extracted_metadata: {
    brand_name?: string;
    generic_name?: string;
    active_ingredients?: string[];
    dosages?: string[];
    indications?: string;
    contraindications?: string;
    warnings_precautions?: string;
    interactions?: string;
    side_effects?: string;
    page_count?: number;
  };
  medication_id?: string | null;
}

export interface ProductIdentifiers {
  set_id?: string;
  spl_id?: string;
  rxcui?: string | string[];
  rxnorm_url?: string;
  product_ndc?: string | string[];
  unii?: string | string[];
  dailymed_url?: string;
  openfda_url?: string;
  [key: string]: unknown;
}

export interface Medication {
  id: string;
  brand_name: string;
  generic_name: string;
  active_ingredients: string[];
  therapeutic_class: string;
  dosage_forms: string;
  purpose?: string;
  indications: string;
  posology: string;
  contraindications: string;
  warnings_precautions: string;
  interactions: string;
  side_effects: string;
  clinical_pharmacology?: string;
  pregnancy?: string;
  overdosage?: string;
  product_identifiers?: ProductIdentifiers;
  openfda_set_id?: string | null;
  openfda_id?: string | null;
  source_url?: string | null;
  image_url?: string | null;
  retrieved_at?: string | null;
  primary_source_authority: string;
  language: string;
  updated_at: string;
  documents: DocumentBrief[];
}

export interface UnifiedSearchChunkHit {
  chunk_id: string;
  document_id: string;
  document_title: string;
  section_title: string;
  page_number?: number;
  excerpt: string;
  score?: number;
  rerank_score?: number;
  semantic_score?: number;
  bm25_score?: number;
  source_authority?: string;
  source_url?: string | null;
}

export interface UnifiedSearchResponse {
  query?: string;
  medicines: Medication[];
  chunks: UnifiedSearchChunkHit[];
}

export interface ComparisonDimension {
  dimension: string;
  values: Record<string, string>;
}

export interface MedicationCompareResponse {
  medications: Medication[];
  matrix: ComparisonDimension[];
  missing_fields?: Record<string, string[]>;
  ai_clinical_synthesis: string;
  interaction_alert?: string | null;
  safety_flags: SafetyFlag[];
  citations: SourceCitation[];
  disclaimer: string;
}

export interface DocumentSummaryResponse {
  document_id: string;
  document_title: string;
  source_authority: string;
  publication_date: string;
  version: string;
  language: string;
  executive_summary: string;
  structured_extraction: {
    brand_name: string;
    generic_name: string;
    active_ingredients: string[];
    dosages: string[];
    indications: string;
    contraindications: string;
    warnings_precautions: string;
    interactions: string;
    side_effects: string;
  };
  key_sections: Record<string, string>;
  citations: SourceCitation[];
  disclaimer: string;
}

export interface PipelineTrace {
  original_query?: string;
  rewritten_query?: string;
  detected_language?: string;
  kb_type?: string;
  retrieval_mode?: string;
  section_filter?: string | null;
  candidate_chunks_retrieved?: number;
  reranked_chunks_used?: number;
  top_semantic_score?: number;
  top_bm25_score?: number;
  top_rerank_score?: number;
  embedding_model?: string;
  reranker_model?: string;
  generation_mode?: string;
  [key: string]: unknown;
}

export interface ChatAskResponse {
  conversation_id: string;
  message_id: string;
  question: string;
  rewritten_query: string;
  answer: string;
  language: string;
  detected_language?: string | null;
  original_source_language?: string;
  confidence_score: number;
  retrieval_quality: 'high' | 'medium' | 'low' | 'insufficient';
  retrieval_mode: string;
  citations: SourceCitation[];
  safety_flags: SafetyFlag[];
  missing_information_notice?: string | null;
  follow_up_suggestions: string[];
  disclaimer: string;
  latency_ms: number;
  cache_hit: boolean;
  pipeline_trace?: PipelineTrace;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  confidence_score?: number | null;
  retrieval_quality?: string | null;
  citations: SourceCitation[];
  safety_flags: SafetyFlag[];
  created_at: string;
  detected_language?: string | null;
  original_source_language?: string;
  missing_information_notice?: string | null;
  pipeline_trace?: PipelineTrace;
  latency_ms?: number;
}

export interface ConversationSummary {
  id: string;
  title: string;
  language: string;
  message_count: number;
  last_message_preview: string;
  created_at: string;
  updated_at: string;
}

export interface ConversationDetail {
  id: string;
  title: string;
  language: string;
  created_at: string;
  updated_at: string;
  messages: ChatMessage[];
}

export interface OpenFDASyncRequest {
  query?: string | null;
  limit: number;
  skip: number;
}

export interface OpenFDASyncResponse {
  fetched_count: number;
  indexed_count: number;
  skipped_count: number;
  medications: string[];
  source_api: string;
  retrieved_at: string;
}

export interface IngestionStatusResponse {
  total_medicines?: number;
  total_medications?: number;
  total_documents?: number;
  total_chunks?: number;
  uploaded_pdfs?: number;
  uploaded_pdf_documents?: number;
  uploaded_pdf_chunks?: number;
  openfda_documents?: number;
  openfda_chunks?: number;
  ollama_status?: string;
  ollama_model?: string;
  generation_mode?: string;
  embedding_model?: string;
  reranker_model?: string;
  last_ingestion_at?: string | null;
  last_sync_at?: string | null;
  [key: string]: unknown;
}

export interface EvaluationItemResult {
  id: string;
  question: string;
  target_drug: string;
  expected_section: string;
  precision_at_k: number;
  recall_at_k: number;
  reciprocal_rank: number;
  faithfulness: number;
  answer_relevance?: number;
  citation_correct: boolean;
  latency_ms: number;
  answer_preview: string;
}

export interface EvaluationBenchmarkResponse {
  k: number;
  total_questions: number;
  precision_at_k: number;
  recall_at_k: number;
  mrr: number;
  answer_faithfulness: number;
  answer_relevance?: number;
  citation_correctness: number;
  avg_latency_ms: number;
  embedding_model: string;
  reranker_model: string;
  evaluated_at: string;
  results: EvaluationItemResult[];
}

export interface AdminDashboardStats {
  total_documents: number;
  total_chunks: number;
  total_medications: number;
  total_users: number;
  total_queries: number;
  unresolved_errors: number;
  avg_latency_ms: number;
  avg_confidence_score: number;
  cache_hit_rate: number;
  cache_backend: string;
  queries_by_quality: { quality: string; count: number }[];
  documents_by_authority: { authority: string; count: number }[];
  recent_latency_trend: {
    query_num: string;
    latency_ms: number;
    confidence: number;
    semantic: number;
  }[];
  safety_triggers_breakdown: { flag: string; count: number }[];
}
