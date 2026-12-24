import axios, { AxiosError } from 'axios';
import type {
  AdminDashboardStats,
  AuthTokenResponse,
  ChatAskResponse,
  ConversationDetail,
  ConversationSummary,
  DocumentBrief,
  DocumentDetail,
  DocumentSummaryResponse,
  EvaluationBenchmarkResponse,
  IngestionStatusResponse,
  KnowledgeBaseType,
  Language,
  Medication,
  MedicationCompareResponse,
  OpenFDASyncRequest,
  OpenFDASyncResponse,
  RetrievalMode,
  UnifiedSearchResponse,
  User,
} from '../types';

export function getOrCreateSessionId(): string {
  const key = 'medirag_session_id';
  let sid = localStorage.getItem(key);
  if (!sid) {
    sid =
      typeof crypto !== 'undefined' && 'randomUUID' in crypto
        ? crypto.randomUUID()
        : `sess-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
    localStorage.setItem(key, sid);
  }
  return sid;
}

export function getStoredToken(): string | null {
  return localStorage.getItem('medirag_token') || localStorage.getItem('pharmarag_token');
}

export const http = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '/api',
  timeout: 45000,
});

http.interceptors.request.use((config) => {
  const token = getStoredToken();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  config.headers['X-Session-ID'] = getOrCreateSessionId();
  return config;
});

http.interceptors.response.use(
  (res) => res,
  (err: AxiosError<{ detail?: unknown }>) => {
    const detail = err.response?.data?.detail;
    const msg =
      typeof detail === 'string'
        ? detail
        : detail
        ? JSON.stringify(detail)
        : err.message || 'API Request failed';
    return Promise.reject(new Error(msg));
  }
);

export const apiClient = {
  // Authentication
  register: async (payload: {
    email: string;
    password: string;
    full_name: string;
    preferred_language: Language;
  }): Promise<AuthTokenResponse> => {
    const { data } = await http.post<AuthTokenResponse>('/auth/register', payload);
    return data;
  },

  login: async (payload: { email: string; password: string }): Promise<AuthTokenResponse> => {
    const { data } = await http.post<AuthTokenResponse>('/auth/login', payload);
    return data;
  },

  me: async (): Promise<User> => {
    const { data } = await http.get<User>('/auth/me');
    return data;
  },

  // Section 12: Medicines & Unified Search
  getMedicines: async (params?: {
    q?: string;
    authority?: string;
    limit?: number;
  }): Promise<Medication[]> => {
    const queryParams: Record<string, string | number> = {};
    if (params?.q) queryParams.q = params.q;
    if (params?.authority && params.authority !== 'ALL') queryParams.authority = params.authority;
    if (params?.limit) queryParams.limit = params.limit;
    const { data } = await http.get<Medication[]>('/medicines', { params: queryParams });
    return data;
  },

  searchMedications: async (params?: { q?: string; authority?: string }): Promise<Medication[]> => {
    return apiClient.getMedicines(params);
  },

  getMedicine: async (id: string): Promise<Medication> => {
    const { data } = await http.get<Medication>(`/medicines/${id}`);
    return data;
  },

  getMedication: async (id: string): Promise<Medication> => {
    return apiClient.getMedicine(id);
  },

  unifiedSearch: async (params: {
    q: string;
    section?: string;
    kb_type?: KnowledgeBaseType;
    limit?: number;
  }): Promise<UnifiedSearchResponse> => {
    const { data } = await http.get<UnifiedSearchResponse>('/search', { params });
    return data;
  },

  compareMedications: async (
    medication_ids: string[],
    language: Language
  ): Promise<MedicationCompareResponse> => {
    const { data } = await http.post<MedicationCompareResponse>('/medications/compare', {
      medication_ids,
      language,
    });
    return data;
  },

  // Section 12: AI Pharmaceutical Chat (POST /api/chat — auto-detects language when omitted)
  askChat: async (payload: {
    question: string;
    conversation_id?: string;
    language?: Language;
    retrieval_mode: RetrievalMode;
    kb_type?: KnowledgeBaseType;
    section_filter?: string;
    source_authority?: string;
    document_id?: string;
    medication_id?: string;
  }): Promise<ChatAskResponse> => {
    const { data } = await http.post<ChatAskResponse>('/chat', payload);
    return data;
  },

  askAssistant: async (payload: {
    question: string;
    conversation_id?: string;
    language?: Language;
    retrieval_mode: RetrievalMode;
    kb_type?: KnowledgeBaseType;
    section_filter?: string;
    source_authority?: string;
    document_id?: string;
    medication_id?: string;
  }): Promise<ChatAskResponse> => {
    return apiClient.askChat(payload);
  },

  // Section 12: Isolated PDF Documents & Scoped PDF Query
  listDocuments: async (params?: {
    authority?: string;
    kb_type?: KnowledgeBaseType;
  }): Promise<DocumentBrief[]> => {
    const queryParams: Record<string, string> = {};
    if (params?.authority && params.authority !== 'ALL') queryParams.authority = params.authority;
    if (params?.kb_type && params.kb_type !== 'all') queryParams.kb_type = params.kb_type;
    const { data } = await http.get<DocumentBrief[]>('/documents', { params: queryParams });
    return data;
  },

  getDocument: async (id: string): Promise<DocumentDetail> => {
    const { data } = await http.get<DocumentDetail>(`/documents/${id}`);
    return data;
  },

  uploadDocument: async (formData: FormData): Promise<DocumentDetail> => {
    const { data } = await http.post<DocumentDetail>('/documents/upload', formData);
    return data;
  },

  queryDocument: async (
    id: string,
    payload: {
      question: string;
      language?: Language;
      retrieval_mode?: RetrievalMode;
    }
  ): Promise<ChatAskResponse> => {
    const { data } = await http.post<ChatAskResponse>(`/documents/${id}/query`, {
      question: payload.question,
      language: payload.language,
      retrieval_mode: payload.retrieval_mode || 'hybrid',
    });
    return data;
  },

  summarizeDocument: async (id: string, language: Language): Promise<DocumentSummaryResponse> => {
    const { data } = await http.post<DocumentSummaryResponse>(`/documents/${id}/summarize`, {
      language,
    });
    return data;
  },

  deleteDocument: async (id: string): Promise<void> => {
    await http.delete(`/documents/${id}`);
  },

  // Section 12: Conversations
  listConversations: async (): Promise<ConversationSummary[]> => {
    const { data } = await http.get<ConversationSummary[]>('/conversations');
    return data;
  },

  getConversation: async (id: string): Promise<ConversationDetail> => {
    const { data } = await http.get<ConversationDetail>(`/conversations/${id}`);
    return data;
  },

  deleteConversation: async (id: string): Promise<void> => {
    await http.delete(`/conversations/${id}`);
  },

  // Section 12: OpenFDA Ingestion & Status
  startIngestion: async (payload: OpenFDASyncRequest): Promise<OpenFDASyncResponse> => {
    const { data } = await http.post<OpenFDASyncResponse>('/ingestion/start', payload);
    return data;
  },

  syncOpenFDA: async (payload: OpenFDASyncRequest): Promise<OpenFDASyncResponse> => {
    return apiClient.startIngestion(payload);
  },

  getIngestionStatus: async (): Promise<IngestionStatusResponse> => {
    const { data } = await http.get<IngestionStatusResponse>('/ingestion/status');
    return data;
  },

  // Evaluation Benchmark
  runEvaluationBenchmark: async (k = 5): Promise<EvaluationBenchmarkResponse> => {
    const { data } = await http.post<EvaluationBenchmarkResponse>(`/evaluation/run?k=${k}`);
    return data;
  },

  getLatestEvaluation: async (): Promise<EvaluationBenchmarkResponse> => {
    const { data } = await http.get<EvaluationBenchmarkResponse>('/evaluation/latest');
    return data;
  },

  // Admin Telemetry
  getAdminStats: async (): Promise<AdminDashboardStats> => {
    const { data } = await http.get<AdminDashboardStats>('/admin/stats');
    return data;
  },

  getAdminQueries: async (): Promise<Record<string, unknown>[]> => {
    const { data } = await http.get<Record<string, unknown>[]>('/admin/queries');
    return data;
  },

  getAdminErrors: async (): Promise<Record<string, unknown>[]> => {
    const { data } = await http.get<Record<string, unknown>[]>('/admin/errors');
    return data;
  },

  resolveAdminError: async (id: string): Promise<{ id: string; resolved: boolean }> => {
    const { data } = await http.patch<{ id: string; resolved: boolean }>(
      `/admin/errors/${id}/resolve`
    );
    return data;
  },

  getAdminUsers: async (): Promise<User[]> => {
    const { data } = await http.get<User[]>('/admin/users');
    return data;
  },

  updateAdminUser: async (
    id: string,
    payload: { role?: User['role']; is_active?: boolean }
  ): Promise<User> => {
    const { data } = await http.patch<User>(`/admin/users/${id}`, payload);
    return data;
  },
};
