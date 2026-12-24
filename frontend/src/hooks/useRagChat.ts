import { useEffect, useRef, useState } from 'react';
import { apiClient } from '../services/api';
import type {
  ChatMessage,
  KnowledgeBaseType,
  Medication,
  RetrievalMode,
} from '../types';

interface UseRagChatOptions {
  conversationId?: string;
  initialQuery?: string;
  initialMedId?: string;
  initialDocId?: string;
  initialKbType?: KnowledgeBaseType;
  initialSection?: string;
  defaultRetrievalMode: RetrievalMode;
  userPresent: boolean;
  ensureSession: () => Promise<unknown>;
  onConversationCreated?: (newId: string) => void;
}

export function useRagChat({
  conversationId,
  initialQuery = '',
  initialMedId,
  initialDocId,
  initialKbType = 'openfda',
  initialSection = '',
  defaultRetrievalMode,
  userPresent,
  ensureSession,
  onConversationCreated,
}: UseRagChatOptions) {
  const [activeConvId, setActiveConvId] = useState<string | undefined>(conversationId);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState<string>(initialQuery);
  const [kbType, setKbType] = useState<KnowledgeBaseType>(initialKbType);
  const [retrievalMode, setRetrievalMode] = useState<RetrievalMode>(defaultRetrievalMode);
  const [sectionFilter, setSectionFilter] = useState<string>(initialSection);
  const [medicationFilter, setMedicationFilter] = useState<string | undefined>(initialMedId);
  const [documentFilter, setDocumentFilter] = useState<string | undefined>(initialDocId);
  const [scopedMedication, setScopedMedication] = useState<Medication | null>(null);

  const [sending, setSending] = useState<boolean>(false);
  const [loadingHistory, setLoadingHistory] = useState<boolean>(false);
  const [followUps, setFollowUps] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);

  const prevRouteConvIdRef = useRef<string | undefined>(conversationId);
  const sendingRef = useRef<boolean>(false);

  useEffect(() => {
    if (medicationFilter) {
      apiClient
        .getMedicine(medicationFilter)
        .then(setScopedMedication)
        .catch(() => setScopedMedication(null));
    } else {
      setScopedMedication(null);
    }
  }, [medicationFilter]);

  useEffect(() => {
    const prevRouteConvId = prevRouteConvIdRef.current;
    prevRouteConvIdRef.current = conversationId;

    if (conversationId) {
      setActiveConvId(conversationId);
      if (userPresent && !sendingRef.current) {
        setLoadingHistory(true);
        apiClient
          .getConversation(conversationId)
          .then((conv) => {
            setMessages(conv.messages);
          })
          .catch((err) =>
            setError(err instanceof Error ? err.message : 'Could not load conversation')
          )
          .finally(() => setLoadingHistory(false));
      }
    } else if (prevRouteConvId !== undefined && !sendingRef.current) {
      setActiveConvId(undefined);
      setMessages([]);
    }
  }, [conversationId, userPresent]);

  const sendQuestion = async (questionText?: string) => {
    const q = (questionText ?? input).trim();
    if (!q || sendingRef.current) return;

    setError(null);
    setInput('');
    sendingRef.current = true;
    setSending(true);

    const optimisticUserMsg: ChatMessage = {
      id: `temp-${Date.now()}`,
      role: 'user',
      content: q,
      citations: [],
      safety_flags: [],
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, optimisticUserMsg]);

    try {
      if (!userPresent) {
        await ensureSession();
      }

      // Omit explicit language so backend detect_query_language answers in exact query language (FR / EN / AR)!
      const resp = await apiClient.askChat({
        question: q,
        conversation_id: activeConvId,
        retrieval_mode: retrievalMode,
        kb_type: kbType,
        section_filter: sectionFilter || undefined,
        medication_id: medicationFilter,
        document_id: documentFilter,
      });

      const assistantMsg: ChatMessage = {
        id: resp.message_id,
        role: 'assistant',
        content: resp.answer,
        confidence_score: resp.confidence_score,
        retrieval_quality: resp.retrieval_quality,
        citations: resp.citations,
        safety_flags: resp.safety_flags,
        created_at: new Date().toISOString(),
        detected_language: resp.detected_language || resp.language,
        original_source_language: resp.original_source_language || 'en',
        missing_information_notice: resp.missing_information_notice,
        pipeline_trace: resp.pipeline_trace || {
          original_query: resp.question,
          rewritten_query: resp.rewritten_query,
          detected_language: resp.detected_language || resp.language,
          kb_type: kbType,
          retrieval_mode: resp.retrieval_mode,
          section_filter: sectionFilter || null,
          reranked_chunks_used: resp.citations?.length ?? 0,
        },
        latency_ms: resp.latency_ms,
      };

      setMessages((prev) => [...prev, assistantMsg]);
      setFollowUps(resp.follow_up_suggestions || []);
      if (!activeConvId) {
        setActiveConvId(resp.conversation_id);
        onConversationCreated?.(resp.conversation_id);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to execute MediRAG query');
    } finally {
      sendingRef.current = false;
      setSending(false);
    }
  };

  const resetConversation = () => {
    setActiveConvId(undefined);
    setMessages([]);
    setFollowUps([]);
    setMedicationFilter(undefined);
    setDocumentFilter(undefined);
    setSectionFilter('');
  };

  return {
    activeConvId,
    messages,
    input,
    setInput,
    kbType,
    setKbType,
    retrievalMode,
    setRetrievalMode,
    sectionFilter,
    setSectionFilter,
    medicationFilter,
    setMedicationFilter,
    documentFilter,
    setDocumentFilter,
    scopedMedication,
    sending,
    loadingHistory,
    followUps,
    error,
    sendQuestion,
    resetConversation,
  };
}
