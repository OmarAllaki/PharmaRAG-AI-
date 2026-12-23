export type Language = 'en' | 'fr' | 'ar';
export type RetrievalMode = 'hybrid' | 'semantic' | 'keyword';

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
}

export interface SafetyFlag {
  code:
    | 'EMERGENCY_ALERT'
    | 'TREATMENT_MODIFICATION_BLOCKED'
    | 'DRUG_INTERACTION_WARNING'
    | 'INSUFFICIENT_EVIDENCE'
    | 'UNVERIFIED_DOSAGE_FILTERED';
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
  created_at: string;
}

export interface DocumentDetail extends DocumentBrief {
  source_url?: string | null;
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
  };
  medication_id?: string | null;
}

export interface Medication {
  id: string;
  brand_name: string;
  generic_name: string;
  active_ingredients: string[];
  therapeutic_class: string;
  dosage_forms: string;
  indications: string;
  posology: string;
  contraindications: string;
  warnings_precautions: string;
  interactions: string;
  side_effects: string;
  primary_source_authority: string;
  language: string;
  updated_at: string;
  documents: DocumentBrief[];
}

export interface ComparisonDimension {
  dimension: string;
  values: Record<string, string>;
}

export interface MedicationCompareResponse {
  medications: Medication[];
  matrix: ComparisonDimension[];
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

export interface ChatAskResponse {
  conversation_id: string;
  message_id: string;
  question: string;
  rewritten_query: string;
  answer: string;
  language: string;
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
