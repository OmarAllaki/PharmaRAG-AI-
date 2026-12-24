import React, { useEffect, useRef, useState } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { CitationDrawer } from '../components/CitationDrawer';
import { MarkdownRenderer } from '../components/MarkdownRenderer';
import { useApp } from '../context/AppContext';
import { apiClient } from '../services/api';
import type { ChatMessage, KnowledgeBaseType, Medication } from '../types';

export const AssistantPage: React.FC = () => {
  const { user, loadingAuth, activateDemoSession } = useApp();
  const { conversationId } = useParams<{ conversationId?: string }>();
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();

  const initialKb: KnowledgeBaseType =
    searchParams.get('kb') === 'uploaded_pdf' ? 'uploaded_pdf' : 'openfda';

  const [activeConvId, setActiveConvId] = useState<string | undefined>(conversationId);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState<string>(searchParams.get('q') || '');
  const [kbType, setKbType] = useState<KnowledgeBaseType>(initialKb);
  const [medicationFilter, setMedicationFilter] = useState<string | undefined>(
    searchParams.get('med') || undefined
  );
  const [scopedMedication, setScopedMedication] = useState<Medication | null>(null);
  const [hasUploadedPdfs, setHasUploadedPdfs] = useState<boolean>(false);

  const [sending, setSending] = useState<boolean>(false);
  const [loadingHistory, setLoadingHistory] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const bottomRef = useRef<HTMLDivElement>(null);
  const autoStartedRef = useRef<boolean>(false);
  const prevRouteConvIdRef = useRef<string | undefined>(conversationId);
  const sendingRef = useRef<boolean>(false);

  useEffect(() => {
    apiClient
      .listDocuments({ kb_type: 'uploaded_pdf' })
      .then((docs) => {
        const pdfs = docs.filter(
          (d) =>
            d.kb_type === 'uploaded_pdf' ||
            d.source_authority === 'LEAFLET' ||
            d.source_authority === 'USER_PDF'
        );
        setHasUploadedPdfs(pdfs.length > 0);
      })
      .catch(() => {});
  }, []);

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
    const prevRoute = prevRouteConvIdRef.current;
    prevRouteConvIdRef.current = conversationId;

    if (conversationId) {
      setActiveConvId(conversationId);
      if (user && !sendingRef.current) {
        setLoadingHistory(true);
        apiClient
          .getConversation(conversationId)
          .then((conv) => setMessages(conv.messages))
          .catch(() => setError('Impossible de charger cette discussion.'))
          .finally(() => setLoadingHistory(false));
      }
    } else if (prevRoute !== undefined && !sendingRef.current) {
      setActiveConvId(undefined);
      setMessages([]);
    }
  }, [conversationId, user]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, sending]);

  const sendQuestion = async (questionText?: string) => {
    const q = (questionText ?? input).trim();
    if (!q || sendingRef.current) return;

    setError(null);
    setInput('');
    sendingRef.current = true;
    setSending(true);

    const optimisticMsg: ChatMessage = {
      id: `temp-${Date.now()}`,
      role: 'user',
      content: q,
      citations: [],
      safety_flags: [],
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, optimisticMsg]);

    try {
      if (!user) {
        await activateDemoSession('admin');
      }

      const resp = await apiClient.askChat({
        question: q,
        conversation_id: activeConvId,
        language: 'fr',
        retrieval_mode: 'hybrid',
        kb_type: kbType,
        medication_id: kbType === 'openfda' ? medicationFilter : undefined,
      });

      const assistantMsg: ChatMessage = {
        id: resp.message_id,
        role: 'assistant',
        content: resp.answer,
        citations: resp.citations,
        safety_flags: resp.safety_flags,
        missing_information_notice: resp.missing_information_notice,
        created_at: new Date().toISOString(),
      };

      setMessages((prev) => [...prev, assistantMsg]);
      if (!activeConvId) {
        setActiveConvId(resp.conversation_id);
        window.history.replaceState(null, '', `/chat/${resp.conversation_id}`);
      }
    } catch {
      setError('Une erreur est survenue lors de la recherche dans les notices.');
    } finally {
      sendingRef.current = false;
      setSending(false);
    }
  };

  useEffect(() => {
    if (loadingAuth || autoStartedRef.current) return;
    const urlQuery = searchParams.get('q');
    const autostart = searchParams.get('autostart');
    if (urlQuery && autostart === '1') {
      autoStartedRef.current = true;
      const nextParams = new URLSearchParams(searchParams);
      nextParams.delete('autostart');
      setSearchParams(nextParams, { replace: true });
      sendQuestion(urlQuery);
    }
  }, [loadingAuth, searchParams]);

  const exampleQuestions = [
    'À quoi sert le Doliprane et quelle est la dose maximale ?',
    'Comment prendre l’Augmentin ?',
    'Quelles sont les précautions avec l’Advil ?',
  ];

  return (
    <div className="max-w-3xl mx-auto px-5 py-8 space-y-6">
      {/* Simple Header */}
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <div className="space-y-1">
          <h1 className="text-2xl font-semibold text-neutral-900 tracking-tight">
            Poser une question
          </h1>
          <p className="text-sm text-neutral-600">
            Obtenez une réponse claire rédigée uniquement à partir des notices officielles.
          </p>
        </div>

        <div className="flex items-center gap-4 text-xs">
          {messages.length > 0 && (
            <button
              type="button"
              onClick={() => {
                setActiveConvId(undefined);
                setMessages([]);
                setMedicationFilter(undefined);
                navigate('/chat');
              }}
              className="text-neutral-600 hover:text-neutral-900 underline underline-offset-4"
            >
              Nouvelle question
            </button>
          )}
          <Link
            to="/history"
            className="text-neutral-600 hover:text-neutral-900 underline underline-offset-4"
          >
            Voir mes questions précédentes
          </Link>
        </div>
      </div>

      {/* Simple 2-Tab Switch ONLY when user has uploaded PDFs */}
      {(hasUploadedPdfs || kbType === 'uploaded_pdf') && (
        <div className="inline-flex rounded border border-neutral-300 bg-white p-0.5 text-xs">
          <button
            type="button"
            onClick={() => setKbType('openfda')}
            className={`px-3 py-1.5 rounded-xs font-medium transition-colors ${
              kbType === 'openfda'
                ? 'bg-neutral-900 text-white'
                : 'text-neutral-600 hover:text-neutral-900'
            }`}
          >
            Notices de médicaments
          </button>
          <button
            type="button"
            onClick={() => {
              setKbType('uploaded_pdf');
              setMedicationFilter(undefined);
            }}
            className={`px-3 py-1.5 rounded-xs font-medium transition-colors ${
              kbType === 'uploaded_pdf'
                ? 'bg-neutral-900 text-white'
                : 'text-neutral-600 hover:text-neutral-900'
            }`}
          >
            Mes documents PDF
          </button>
        </div>
      )}

      {scopedMedication && kbType === 'openfda' && (
        <div className="inline-flex items-center gap-2 px-3 py-1 rounded border border-neutral-300 bg-white text-xs text-neutral-700">
          <span>Notice sélectionnée : {scopedMedication.brand_name}</span>
          <button
            type="button"
            onClick={() => setMedicationFilter(undefined)}
            className="text-neutral-400 hover:text-neutral-900"
          >
            ✕
          </button>
        </div>
      )}

      {/* Conversation or Starter Examples */}
      {loadingHistory ? (
        <p className="py-10 text-sm text-neutral-500">Chargement de la discussion...</p>
      ) : messages.length === 0 ? (
        <div className="space-y-3 pt-2">
          <p className="text-xs font-medium text-neutral-500">Exemples de questions :</p>
          <div className="space-y-2">
            {exampleQuestions.map((q, idx) => (
              <button
                key={idx}
                type="button"
                onClick={() => sendQuestion(q)}
                className="w-full text-left px-4 py-3 rounded-md bg-white border border-neutral-200 hover:border-neutral-400 text-sm text-neutral-800 transition-colors block"
              >
                « {q} »
              </button>
            ))}
          </div>
        </div>
      ) : (
        <div className="space-y-5">
          {messages.map((msg) => (
            <div key={msg.id}>
              {msg.role === 'user' ? (
                <div className="mb-1">
                  <p className="text-base font-semibold text-neutral-900">{msg.content}</p>
                </div>
              ) : (
                <div className="bg-white border border-neutral-200 rounded-md p-5 space-y-3">
                  {msg.safety_flags && msg.safety_flags.length > 0 && (
                    <div className="space-y-2">
                      {msg.safety_flags.map((flag, i) => (
                        <div
                          key={i}
                          className="rounded border border-amber-200 bg-amber-50/70 px-3.5 py-2.5 text-xs text-amber-900 leading-relaxed"
                        >
                          {flag.message}
                        </div>
                      ))}
                    </div>
                  )}

                  <MarkdownRenderer content={msg.content} />
                  <CitationDrawer citations={msg.citations} />
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {sending && (
        <p className="text-xs text-neutral-500">Consultation des notices en cours...</p>
      )}

      {error && (
        <div className="rounded-md border border-red-200 bg-red-50 px-4 py-3 text-xs text-red-800">
          {error}
        </div>
      )}

      {/* Question Input Form */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          sendQuestion();
        }}
        className="pt-2 flex flex-col sm:flex-row gap-2"
      >
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          disabled={sending}
          placeholder="Écrivez votre question en français..."
          className="flex-1 px-4 py-2.5 rounded-md border border-neutral-300 bg-white text-sm text-neutral-900 placeholder:text-neutral-400 focus:outline-none focus:border-neutral-900"
        />
        <button
          type="submit"
          disabled={sending || !input.trim()}
          className="px-5 py-2.5 rounded-md bg-neutral-900 hover:bg-neutral-800 text-white text-sm font-medium disabled:opacity-45 transition-colors"
        >
          Envoyer
        </button>
      </form>

      <div ref={bottomRef} />
    </div>
  );
};
