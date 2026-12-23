import React, { useEffect, useRef, useState } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import {
  AlertOctagon,
  AlertTriangle,
  Bot,
  CheckCircle2,
  Loader2,
  PlusCircle,
  Send,
  SlidersHorizontal,
  Sparkles,
  User as UserIcon,
} from 'lucide-react';
import { apiClient } from '../api/client';
import { CitationList } from '../components/CitationList';
import { MarkdownRenderer } from '../components/MarkdownRenderer';
import { useApp } from '../context/AppContext';
import type { ChatMessage, RetrievalMode, SafetyFlag } from '../types';

export const AssistantPage: React.FC = () => {
  const { user, language, t } = useApp();
  const { conversationId } = useParams<{ conversationId?: string }>();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();

  const [activeConvId, setActiveConvId] = useState<string | undefined>(conversationId);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState<string>(searchParams.get('q') || '');
  const [retrievalMode, setRetrievalMode] = useState<RetrievalMode>('hybrid');
  const [authorityFilter, setAuthorityFilter] = useState<string>('ALL');
  const [medicationFilter] = useState<string | undefined>(searchParams.get('med') || undefined);
  const [sending, setSending] = useState<boolean>(false);
  const [loadingHistory, setLoadingHistory] = useState<boolean>(false);
  const [followUps, setFollowUps] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    setActiveConvId(conversationId);
    if (conversationId && user) {
      setLoadingHistory(true);
      apiClient
        .getConversation(conversationId)
        .then((conv) => {
          setMessages(conv.messages);
        })
        .catch((err) => setError(err instanceof Error ? err.message : 'Could not load conversation'))
        .finally(() => setLoadingHistory(false));
    } else if (!conversationId) {
      setMessages([]);
    }
  }, [conversationId, user]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, sending]);

  const samplePrompts = [
    t(
      'What is Clamoxyl (Amoxicillin) used for and what are its contraindications?',
      'À quoi sert Clamoxyl (Amoxicilline) et quelles sont ses contre-indications ?',
      'ما هي دواعي وموانع استعمال دواء كلاموكسيل (أموكسيسيلين)؟'
    ),
    t(
      'What precautions and maximum daily dosage are documented in the Doliprane ANSM leaflet?',
      'Quelles précautions et posologie maximale figurent dans la notice ANSM du Doliprane ?',
      'ما هي الاحتياطات والجرعة القصوى المذكورة في نشرة دوليبران الرسمية؟'
    ),
    t(
      'Are there documented drug interactions between Omeprazole (Mopral) and Clopidogrel?',
      'Quelles sont les interactions documentées entre l’Oméprazole (Mopral) et le Clopidogrel ?',
      'هل توجد تفاعلات دوائية موثقة بين أوميبرازول وكلوبيدوغريل؟'
    ),
    t(
      'What are the known side effects and lactic acidosis warnings for Glucophage (Metformin)?',
      'Quels sont les effets indésirables et mises en garde du Glucophage (Metformine) ?',
      'ما هي الأعراض الجانبية وتحذيرات الحماض اللبني لدواء جلوكوفاج (ميتفورمين)؟'
    ),
  ];

  const sendQuestion = async (questionText?: string) => {
    const q = (questionText ?? input).trim();
    if (!q || sending) return;
    if (!user) {
      navigate('/auth');
      return;
    }

    setError(null);
    setInput('');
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
      const resp = await apiClient.askAssistant({
        question: q,
        conversation_id: activeConvId,
        language,
        retrieval_mode: retrievalMode,
        source_authority: authorityFilter === 'ALL' ? undefined : authorityFilter,
        medication_id: medicationFilter,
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
      };

      setMessages((prev) => [...prev, assistantMsg]);
      setFollowUps(resp.follow_up_suggestions || []);
      if (!activeConvId) {
        setActiveConvId(resp.conversation_id);
        window.history.replaceState(null, '', `/assistant/${resp.conversation_id}`);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to process pharmaceutical query');
    } finally {
      setSending(false);
    }
  };

  const renderSafetyFlags = (flags: SafetyFlag[]) => {
    if (!flags || flags.length === 0) return null;
    return (
      <div className="space-y-2 mb-3">
        {flags.map((flag, i) => {
          const isCritical = flag.severity === 'critical';
          const isHigh = flag.severity === 'high';
          return (
            <div
              key={i}
              className={`rounded-xl px-3.5 py-2.5 border flex items-start gap-2.5 text-xs ${
                isCritical
                  ? 'bg-rose-50 dark:bg-rose-950/60 border-rose-300 dark:border-rose-800 text-rose-800 dark:text-rose-200'
                  : isHigh
                  ? 'bg-amber-50 dark:bg-amber-950/50 border-amber-300 dark:border-amber-800 text-amber-900 dark:text-amber-200'
                  : 'bg-sky-50 dark:bg-sky-950/40 border-sky-200 dark:border-sky-800 text-sky-800 dark:text-sky-200'
              }`}
            >
              {isCritical ? (
                <AlertOctagon className="w-4 h-4 shrink-0 mt-0.5 text-rose-600 animate-pulse" />
              ) : (
                <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
              )}
              <div>
                <span className="font-bold uppercase tracking-wide me-1.5">[{flag.code}]</span>
                <span>{flag.message}</span>
              </div>
            </div>
          );
        })}
      </div>
    );
  };

  if (!user) {
    return (
      <div className="rounded-3xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-10 text-center space-y-4">
        <Bot className="w-12 h-12 mx-auto text-sky-600 dark:text-teal-400" />
        <h2 className="text-xl font-bold">
          {t(
            'Sign in to access the PharmaRAG Clinical Assistant',
            'Connectez-vous pour utiliser l’Assistant IA PharmaRAG',
            'يرجى تسجيل الدخول لاستخدام المساعد الدوائي الذكي'
          )}
        </h2>
        <p className="text-sm text-slate-600 dark:text-slate-400 max-w-md mx-auto">
          {t(
            'Authentication enables multi-turn conversation memory, citation tracking, and safety telemetry.',
            'La connexion active la mémoire conversationnelle, la sauvegarde de l’historique et le suivi des sources.',
            'يتيح تسجيل الدخول حفظ سجل المحادثات والسياق الطبي وتوثيق المراجع.'
          )}
        </p>
        <Link
          to="/auth"
          className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-sky-600 hover:bg-sky-700 text-white text-sm font-semibold transition"
        >
          {t('Sign In / Demo Access', 'Connexion / Compte Démo', 'تسجيل الدخول / حساب تجريبي')}
        </Link>
      </div>
    );
  }

  return (
    <div className="flex flex-col h-[calc(100vh-11.5rem)] min-h-[560px] rounded-3xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm overflow-hidden animate-fade-in">
      {/* Assistant Toolbar */}
      <div className="px-5 py-3.5 border-b border-slate-200 dark:border-slate-800 flex flex-wrap items-center justify-between gap-3 bg-slate-50/70 dark:bg-slate-900">
        <div className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-xl bg-gradient-to-br from-sky-600 to-teal-500 text-white flex items-center justify-center">
            <Bot className="w-4 h-4" />
          </div>
          <div>
            <h1 className="text-sm font-bold text-slate-900 dark:text-white">
              {t(
                'PharmaRAG Clinical Assistant',
                'Assistant Pharmaceutique RAG',
                'المساعد الدوائي الذكي PharmaRAG'
              )}
            </h1>
            <p className="text-[11px] text-slate-500 dark:text-slate-400">
              {t(
                'Grounded exclusively in verified pharmaceutical leaflets',
                'Réponses fondées exclusivement sur les notices vérifiées',
                'إجابات موثقة حصرياً من النشرات الدوائية المعتمدة'
              )}
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="flex items-center gap-1.5 text-xs">
            <SlidersHorizontal className="w-3.5 h-3.5 text-slate-400" />
            <select
              value={retrievalMode}
              onChange={(e) => setRetrievalMode(e.target.value as RetrievalMode)}
              className="px-2.5 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 text-xs font-medium"
            >
              <option value="hybrid">Hybrid (BM25 + pgvector)</option>
              <option value="semantic">Semantic (pgvector)</option>
              <option value="keyword">Keyword (BM25)</option>
            </select>
          </div>

          <select
            value={authorityFilter}
            onChange={(e) => setAuthorityFilter(e.target.value)}
            className="px-2.5 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 text-xs font-medium"
          >
            <option value="ALL">{t('All Authorities', 'Toutes Sources', 'جميع المصادر')}</option>
            <option value="ANSM">ANSM (France)</option>
            <option value="EMA">EMA (Europe)</option>
            <option value="FDA">FDA (USA)</option>
            <option value="WHO">WHO (Global)</option>
            <option value="MOROCCO_MOH">Morocco MoH (DMP)</option>
            <option value="LEAFLET">Uploaded Leaflets</option>
          </select>

          <button
            type="button"
            onClick={() => {
              setActiveConvId(undefined);
              setMessages([]);
              setFollowUps([]);
              navigate('/assistant');
            }}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-sky-50 dark:bg-sky-950/60 text-sky-700 dark:text-teal-300 border border-sky-200 dark:border-sky-800 text-xs font-semibold hover:bg-sky-100 transition"
          >
            <PlusCircle className="w-3.5 h-3.5" />
            {t('New Chat', 'Nouvelle Discussion', 'محادثة جديدة')}
          </button>
        </div>
      </div>

      {/* Chat Stream */}
      <div className="flex-1 overflow-y-auto p-5 space-y-5">
        {loadingHistory ? (
          <div className="flex items-center justify-center py-16 text-slate-500 gap-2 text-sm">
            <Loader2 className="w-5 h-5 animate-spin text-sky-600" />
            {t('Loading conversation context...', 'Chargement de la conversation...', 'جاري تحميل المحادثة...')}
          </div>
        ) : messages.length === 0 ? (
          <div className="max-w-2xl mx-auto py-8 text-center space-y-6">
            <div className="w-14 h-14 mx-auto rounded-2xl bg-gradient-to-br from-sky-500/15 to-teal-500/15 text-sky-600 dark:text-teal-400 flex items-center justify-center">
              <Sparkles className="w-7 h-7" />
            </div>
            <div>
              <h2 className="text-lg font-bold text-slate-900 dark:text-white mb-1">
                {t(
                  'Ask a Pharmaceutical Question',
                  'Posez une Question Pharmaceutique',
                  'اطرح سؤالك الدوائي'
                )}
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                {t(
                  'Every answer includes retrieval confidence indicators, clinical safety guardrails, and exact document excerpts.',
                  'Chaque réponse inclut un indicateur de confiance, des garde-fous médicaux et les extraits exacts des notices.',
                  'تتضمن كل إجابة مؤشر موثوقية البحث وضوابط السلامة الطبية والاقتباسات الدقيقة من النشرات الرسمية.'
                )}
              </p>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 text-start">
              {samplePrompts.map((prompt, idx) => (
                <button
                  key={idx}
                  type="button"
                  onClick={() => sendQuestion(prompt)}
                  className="p-3.5 rounded-2xl border border-slate-200 dark:border-slate-800 hover:border-sky-400 dark:hover:border-teal-500 bg-slate-50/70 dark:bg-slate-950/60 text-xs text-slate-700 dark:text-slate-300 font-medium transition"
                >
                  {prompt}
                </button>
              ))}
            </div>
          </div>
        ) : (
          messages.map((msg) => (
            <div
              key={msg.id}
              className={`flex items-start gap-3 ${
                msg.role === 'user' ? 'justify-end' : 'justify-start'
              }`}
            >
              {msg.role === 'assistant' && (
                <div className="w-8 h-8 rounded-xl bg-gradient-to-br from-sky-600 to-teal-500 text-white flex items-center justify-center shrink-0 mt-1">
                  <Bot className="w-4 h-4" />
                </div>
              )}

              <div
                className={`max-w-3xl rounded-2xl p-4 ${
                  msg.role === 'user'
                    ? 'bg-gradient-to-r from-sky-600 to-teal-500 text-white shadow-sm'
                    : 'bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 w-full'
                }`}
              >
                {msg.role === 'user' ? (
                  <p className="text-sm whitespace-pre-wrap">{msg.content}</p>
                ) : (
                  <div>
                    {/* Confidence & Quality Indicator Header */}
                    <div className="flex flex-wrap items-center justify-between gap-2 pb-2.5 mb-3 border-b border-slate-200/80 dark:border-slate-800 text-xs">
                      <div className="flex items-center gap-2">
                        <CheckCircle2 className="w-4 h-4 text-teal-600 dark:text-teal-400" />
                        <span className="font-semibold text-slate-700 dark:text-slate-300">
                          {t('Retrieval Quality:', 'Qualité RAG :', 'جودة الاسترجاع:')}
                        </span>
                        <span
                          className={`px-2 py-0.5 rounded-full font-bold uppercase text-[10px] ${
                            msg.retrieval_quality === 'high'
                              ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/50 dark:text-emerald-300'
                              : msg.retrieval_quality === 'medium'
                              ? 'bg-sky-100 text-sky-800 dark:bg-sky-900/50 dark:text-sky-300'
                              : msg.retrieval_quality === 'low'
                              ? 'bg-amber-100 text-amber-800 dark:bg-amber-900/50 dark:text-amber-300'
                              : 'bg-slate-200 text-slate-700 dark:bg-slate-800 dark:text-slate-300'
                          }`}
                        >
                          {msg.retrieval_quality || 'verified'}
                        </span>
                      </div>
                      {typeof msg.confidence_score === 'number' && (
                        <span className="text-[11px] font-semibold text-slate-500 dark:text-slate-400">
                          Confidence: {Math.round(msg.confidence_score * 100)}%
                        </span>
                      )}
                    </div>

                    {renderSafetyFlags(msg.safety_flags)}
                    <MarkdownRenderer content={msg.content} />
                    <CitationList citations={msg.citations} />
                  </div>
                )}
              </div>

              {msg.role === 'user' && (
                <div className="w-8 h-8 rounded-xl bg-slate-200 dark:bg-slate-800 text-slate-700 dark:text-slate-300 flex items-center justify-center shrink-0 mt-1">
                  <UserIcon className="w-4 h-4" />
                </div>
              )}
            </div>
          ))
        )}

        {sending && (
          <div className="flex items-center gap-3 text-xs text-slate-500 dark:text-slate-400 ps-11">
            <Loader2 className="w-4 h-4 animate-spin text-teal-500" />
            <span>
              {t(
                'Executing contextual query rewrite, hybrid pgvector + BM25 search, Cross-Encoder reranking & dosage safety verification...',
                'Recherche hybride pgvector + BM25, reranking et vérification de sécurité des dosages en cours...',
                'جاري تنفيذ البحث الهجين وإعادة الترتيب والتحقق من سلامة الجرعات...'
              )}
            </span>
          </div>
        )}

        {error && (
          <div className="rounded-xl bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-800 p-3 text-xs text-rose-700 dark:text-rose-300">
            {error}
          </div>
        )}

        <div ref={bottomRef} />
      </div>

      {/* Suggested Follow-Ups */}
      {followUps.length > 0 && !sending && (
        <div className="px-5 py-2 border-t border-slate-100 dark:border-slate-800/80 flex flex-wrap gap-2 bg-slate-50/40 dark:bg-slate-900/50">
          {followUps.map((q, idx) => (
            <button
              key={idx}
              type="button"
              onClick={() => sendQuestion(q)}
              className="text-[11px] px-3 py-1 rounded-full border border-sky-200 dark:border-sky-800 bg-white dark:bg-slate-950 text-sky-700 dark:text-teal-300 hover:bg-sky-50 transition"
            >
              {q}
            </button>
          ))}
        </div>
      )}

      {/* Input Composer */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          sendQuestion();
        }}
        className="p-4 border-t border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 flex items-center gap-2.5"
      >
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          disabled={sending}
          placeholder={t(
            'Ask about indications, contraindications, side effects, interactions, or leaflet precautions...',
            'Posez votre question sur les indications, contre-indications, effets indésirables ou interactions...',
            'اسأل عن دواعي الاستعمال، موانع الاستعمال، الأعراض الجانبية أو التفاعلات الدوائية...'
          )}
          className="flex-1 px-4 py-3 rounded-2xl border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-sm focus:outline-none focus:ring-2 focus:ring-sky-500"
        />
        <button
          type="submit"
          disabled={sending || !input.trim()}
          className="px-5 py-3 rounded-2xl bg-gradient-to-r from-sky-600 to-teal-500 hover:from-sky-700 hover:to-teal-600 text-white font-semibold text-sm flex items-center gap-2 disabled:opacity-50 transition shadow-sm"
        >
          {sending ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
          <span className="hidden sm:inline">{t('Ask AI', 'Envoyer', 'إرسال')}</span>
        </button>
      </form>
    </div>
  );
};
