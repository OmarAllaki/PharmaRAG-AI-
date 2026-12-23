import type {
  AdminDashboardStats,
  AuthTokenResponse,
  ChatAskResponse,
  ConversationDetail,
  ConversationSummary,
  DocumentBrief,
  DocumentDetail,
  DocumentSummaryResponse,
  Language,
  Medication,
  MedicationCompareResponse,
  RetrievalMode,
  User,
} from '../types';

const API_BASE = import.meta.env.VITE_API_BASE_URL || '/api/v1';

function getStoredToken(): string | null {
  return localStorage.getItem('pharmarag_token');
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(options.headers || {});
  if (token) {
    headers.set('Authorization', `Bearer ${token}`);
  }
  if (!(options.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (response.status === 204) {
    return undefined as T;
  }

  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const message = data?.detail || `Request failed with status ${response.status}`;
    throw new Error(typeof message === 'string' ? message : JSON.stringify(message));
  }
  return data as T;
}

export const apiClient = {
  // Authentication
  register: (payload: {
    email: string;
    password: string;
    full_name: string;
    preferred_language: Language;
  }) =>
    request<AuthTokenResponse>('/auth/register', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  login: (payload: { email: string; password: string }) =>
    request<AuthTokenResponse>('/auth/login', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  me: () => request<User>('/auth/me'),

  // Medications
  searchMedications: (params?: { q?: string; authority?: string }) => {
    const qs = new URLSearchParams();
    if (params?.q) qs.set('q', params.q);
    if (params?.authority && params.authority !== 'ALL') qs.set('authority', params.authority);
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return request<Medication[]>(`/medications${suffix}`);
  },

  getMedication: (id: string) => request<Medication>(`/medications/${id}`),

  compareMedications: (medication_ids: string[], language: Language) =>
    request<MedicationCompareResponse>('/medications/compare', {
      method: 'POST',
      body: JSON.stringify({ medication_ids, language }),
    }),

  // Documents
  listDocuments: (authority?: string) => {
    const qs = authority && authority !== 'ALL' ? `?authority=${encodeURIComponent(authority)}` : '';
    return request<DocumentBrief[]>(`/documents${qs}`);
  },

  getDocument: (id: string) => request<DocumentDetail>(`/documents/${id}`),

  uploadDocument: (formData: FormData) =>
    request<DocumentDetail>('/documents/upload', {
      method: 'POST',
      body: formData,
    }),

  summarizeDocument: (id: string, language: Language) =>
    request<DocumentSummaryResponse>(`/documents/${id}/summarize`, {
      method: 'POST',
      body: JSON.stringify({ language }),
    }),

  deleteDocument: (id: string) =>
    request<void>(`/documents/${id}`, {
      method: 'DELETE',
    }),

  // AI Assistant & Conversations
  askAssistant: (payload: {
    question: string;
    conversation_id?: string;
    language: Language;
    retrieval_mode: RetrievalMode;
    source_authority?: string;
    document_id?: string;
    medication_id?: string;
  }) =>
    request<ChatAskResponse>('/chat/ask', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  listConversations: () => request<ConversationSummary[]>('/conversations'),

  getConversation: (id: string) => request<ConversationDetail>(`/conversations/${id}`),

  deleteConversation: (id: string) =>
    request<void>(`/conversations/${id}`, {
      method: 'DELETE',
    }),

  // Admin Dashboard
  getAdminStats: () => request<AdminDashboardStats>('/admin/stats'),
  getAdminQueries: () => request<Record<string, unknown>[]>('/admin/queries'),
  getAdminErrors: () => request<Record<string, unknown>[]>('/admin/errors'),
  resolveAdminError: (id: string) =>
    request<{ id: string; resolved: boolean }>(`/admin/errors/${id}/resolve`, {
      method: 'PATCH',
    }),
  getAdminUsers: () => request<User[]>('/admin/users'),
  updateAdminUser: (id: string, payload: { role?: User['role']; is_active?: boolean }) =>
    request<User>(`/admin/users/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
};
