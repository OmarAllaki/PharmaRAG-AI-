import React, { useEffect, useRef, useState } from 'react';
import { useNavigate, useParams, useSearchParams } from 'react-router-dom';
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  Database,
  FileUp,
  Globe,
  Layers,
  Loader2,
  MessageSquare,
  Plus,
  Send,
  X,
} from 'lucide-react';
import { CitationDrawer } from '../components/CitationDrawer';
import { MarkdownRenderer } from '../components/MarkdownRenderer';
import { PipelineTraceCard } from '../components/PipelineTraceCard';
import { useApp } from '../context/AppContext';
import { useRagChat } from '../hooks/useRagChat';
import { apiClient } from '../services/api';
import type { KnowledgeBaseType, Medication, RetrievalMode, SafetyFlag } from '../types';
import { isArabicText } from '../utils/clinicalDomains';

const OPENFDA_SECTIONS = [
  { value: '', labelEn: 'All Sections', labelFr: 'Toutes les rubriques', labelAr: 'جميع الأقسام' },
  { value: 'Purpose', labelEn: 'Purpose', labelFr: 'Rôle (Purpose)', labelAr: 'الغرض الدوائي' },
  { value: 'Indications', labelEn: 'Indications & Usage', labelFr: 'Indications', labelAr: 'دواعي الاستعمال' },
  { value: 'Posology & Dosage', labelEn: 'Dosage & Administration', labelFr: 'Posologie & Administration', labelAr: 'الجرعات وطريقة الإعطاء' },
  { value: 'Contraindications', labelEn: 'Contraindications', labelFr: 'Contre-indications', labelAr: 'موانع الاستعمال' },
  { value: 'Warnings & Precautions', labelEn: 'Warnings & Precautions', labelFr: 'Mises en garde', labelAr: 'التحذيرات والاحتياطات' },
  { value: 'Side Effects', labelEn: 'Adverse Reactions', labelFr: 'Effets indésirables', labelAr: 'الأعراض الجانبية' },
  { value: 'Drug Interactions', labelEn: 'Drug Interactions', labelFr: 'Interactions médicamenteuses', labelAr: 'التفاعلات الدوائية' },
  { value: 'Clinical Pharmacology', labelEn: 'Clinical Pharmacology', labelFr: 'Pharmacologie clinique', labelAr: 'علم الأدوية السريري' },
  { value: 'Pregnancy', labelEn: 'Pregnancy & Lactation', labelFr: 'Grossesse & Allaitement', labelAr: 'الحمل والرضاعة' },
  { value: 'Overdosage', labelEn: 'Overdosage', labelFr: 'Surdosage', labelAr: 'الجرعة الزائدة' },
];

export const AssistantPage: React.FC = () => {
  const { user, loadingAuth, defaultRetrievalMode, activateDemoSession, language, t } = useApp();
  const { conversationId } = useParams<{ conversationId?: string }>();
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();

  const initialKbParam = searchParams.get('kb');
  const initialKb: KnowledgeBaseType =
    initialKbParam === 'uploaded_pdf' || initialKbParam === 'all' ? initialKbParam : 'openfda';

  const {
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
  } = useRagChat({
    conversationId,
    initialQuery: searchParams.get('q') || '',
    initialMedId: searchParams.get('med') || undefined,
    initialDocId: searchParams.get('doc') || undefined,
    initialKbType: initialKb,
    initialSection: searchParams.get('section') || '',
    defaultRetrievalMode,
    userPresent: Boolean(user),
    ensureSession: () => activateDemoSession('admin'),
    onConversationCreated: (newId) => {
      window.history.replaceState(null, '', `/chat/${newId}`);
    },
  });

  const [medicines, setMedicines] = useState<Medication[]>([]);
  const bottomRef = useRef<HTMLDivElement>(null);
  const autoStartedRef = useRef<boolean>(false);

  useEffect(() => {
    apiClient
      .getMedicines({ limit: 250 })
      .then(setMedicines)
      .catch(() => {});
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, sending]);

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

  // Trilingual starter questions demonstrating automatic FR / EN / AR language detection!
  const starterPrompts =
    kbType === 'uploaded_pdf'
      ? [
          t(
            'What are the main indications and warnings in my uploaded PDF leaflet?',
            'Quelles sont les indications et mises en garde principales dans mon PDF importé ?',
            'ما هي دواعي الاستعمال والتحذيرات الرئيسية في ملف PDF المرفوع؟'
          ),
          t(
            'Which pages mention contraindications or adverse reactions in my PDF?',
            'Quelles pages mentionnent les contre-indications ou effets indésirables dans ce PDF ?',
            'ما هي الصفحات التي تذكر موانع الاستعمال أو الأعراض الجانبية في هذا الملف؟'
          ),
        ]
      : [
          'Quelles sont les indications, contre-indications et mises en garde pour Ibuprofen ?',
          'What drug interactions and adverse reactions are documented in the OpenFDA label for Omeprazole?',
          'ما هي دواعي الاستعمال والتحذيرات الخاصة بدواء Amoxicillin حسب نشرة OpenFDA؟',
          'Can I safely combine Warfarin with Ibuprofen, or is there an interaction risk?',
        ];

  const renderSafetyFlags = (flags: SafetyFlag[], missingNotice?: string | null) => {
    const hasFlags = flags && flags.length > 0;
    if (!hasFlags && !missingNotice) return null;

    return (
      <div className="space-y-2 mb-3">
        {flags?.map((flag, i) => (
          <div
            key={i}
            className={`rounded-md px-3 py-2 border flex items-start gap-2 text-xs ${
              flag.severity === 'critical'
                ? 'bg-red-50 border-red-200 text-red-900 dark:bg-red-950/50 dark:border-red-800 dark:text-red-200'
                : 'bg-amber-50 border-amber-200 text-amber-900 dark:bg-amber-950/40 dark:border-amber-800 dark:text-amber-200'
            }`}
          >
            <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
            <div>
              <span className="font-mono text-[10px] font-bold uppercase me-1.5">[{flag.code}]</span>
              <span>{flag.message}</span>
            </div>
          </div>
        ))}

        {missingNotice && (
          <div className="rounded-md px-3 py-2 border border-zinc-200 dark:border-zinc-700 bg-zinc-50 dark:bg-zinc-900 flex items-start gap-2 text-xs text-zinc-700 dark:text-zinc-300">
            <AlertCircle className="w-4 h-4 text-teal-600 shrink-0 mt-0.5" />
            <span>{missingNotice}</span>
          </div>
        )}
      </div>
    );
  };

  const inputIsRtl = isArabicText(input);

  return (
    <div className="rounded-lg bg-white dark:bg-[#121215] border border-zinc-200 dark:border-zinc-800 overflow-hidden flex flex-col min-h-[640px] h-[calc(100vh-10.5rem)]">
      {/* Top ChatGPT / Linear Control Header */}
      <div className="px-4 py-3 border-b border-zinc-200 dark:border-zinc-800 bg-[#FAFAFA] dark:bg-[#09090B] space-y-2.5">
        <div className="flex flex-wrap items-center justify-between gap-2.5">
          {/* Knowledge Base Source Selector */}
          <div className="inline-flex rounded-md border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-[#121215] p-0.5 gap-0.5">
            <button
              type="button"
              onClick={() => {
                setKbType('openfda');
                setDocumentFilter(undefined);
              }}
              className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded text-xs font-semibold transition-colors ${
                kbType === 'openfda'
                  ? 'bg-zinc-900 text-white dark:bg-teal-600'
                  : 'text-zinc-600 dark:text-zinc-400 hover:text-zinc-900 dark:hover:text-white'
              }`}
            >
              <Database className="w-3.5 h-3.5" />
              <span>{t('OpenFDA Labels', 'Notices OpenFDA', 'نشرات OpenFDA')}</span>
            </button>

            <button
              type="button"
              onClick={() => {
                setKbType('uploaded_pdf');
                setMedicationFilter(undefined);
              }}
              className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded text-xs font-semibold transition-colors ${
                kbType === 'uploaded_pdf'
                  ? 'bg-zinc-900 text-white dark:bg-teal-600'
                  : 'text-zinc-600 dark:text-zinc-400 hover:text-zinc-900 dark:hover:text-white'
              }`}
            >
              <FileUp className="w-3.5 h-3.5" />
              <span>{t('My Uploaded PDFs', 'Mes PDF Importés', 'ملفات PDF المرفوعة')}</span>
            </button>

            <button
              type="button"
              onClick={() => setKbType('all')}
              className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded text-xs font-semibold transition-colors ${
                kbType === 'all'
                  ? 'bg-zinc-900 text-white dark:bg-teal-600'
                  : 'text-zinc-600 dark:text-zinc-400 hover:text-zinc-900 dark:hover:text-white'
              }`}
            >
              <Layers className="w-3.5 h-3.5" />
              <span>{t('All Sources', 'Toutes Sources', 'جميع المصادر')}</span>
            </button>
          </div>

          <button
            type="button"
            onClick={() => {
              resetConversation();
              navigate('/chat');
            }}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-[#121215] hover:border-teal-600 text-xs font-semibold transition-colors"
          >
            <Plus className="w-3.5 h-3.5 text-teal-600" />
            <span>{t('New Chat', 'Nouveau Chat', 'محادثة جديدة')}</span>
          </button>
        </div>

        {/* Retrieval Strategy & Scope Filters */}
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <select
            value={retrievalMode}
            onChange={(e) => setRetrievalMode(e.target.value as RetrievalMode)}
            aria-label="Retrieval Mode"
            className="px-2.5 py-1.5 rounded-md border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-[#121215] font-medium"
          >
            <option value="hybrid">
              {t('Hybrid (Vector + BM25 + Reranker)', 'Hybride (Vecteur + BM25 + Reranker)', 'بحث هجين')}
            </option>
            <option value="semantic">
              {t('Semantic Vector (BGE-M3)', 'Vectoriel Sémantique (BGE-M3)', 'بحث دلالي')}
            </option>
            <option value="keyword">
              {t('Lexical Keyword (BM25)', 'Lexical Mots-clés (BM25)', 'بحث معجمي')}
            </option>
          </select>

          {kbType !== 'uploaded_pdf' && (
            <select
              value={medicationFilter || ''}
              onChange={(e) => setMedicationFilter(e.target.value || undefined)}
              aria-label="Medicine Scope"
              className="px-2.5 py-1.5 rounded-md border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-[#121215] font-medium max-w-[220px]"
            >
              <option value="">
                {t('All OpenFDA Medicines', 'Tous les médicaments OpenFDA', 'جميع أدوية OpenFDA')}
              </option>
              {medicines.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.brand_name} ({m.generic_name.split('(')[0].trim()})
                </option>
              ))}
            </select>
          )}

          <select
            value={sectionFilter}
            onChange={(e) => setSectionFilter(e.target.value)}
            aria-label="Clinical Section Filter"
            className="px-2.5 py-1.5 rounded-md border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-[#121215] font-medium"
          >
            {OPENFDA_SECTIONS.map((sec) => (
              <option key={sec.value} value={sec.value}>
                {language === 'fr' ? sec.labelFr : language === 'ar' ? sec.labelAr : sec.labelEn}
              </option>
            ))}
          </select>

          {(scopedMedication || documentFilter) && (
            <span className="inline-flex items-center gap-1 px-2 py-1 rounded bg-teal-50 text-teal-800 border border-teal-200 dark:bg-teal-950/60 dark:text-teal-300 dark:border-teal-800 font-mono text-[11px]">
              {scopedMedication ? scopedMedication.brand_name : 'Scoped PDF'}
              <button
                type="button"
                onClick={() => {
                  setMedicationFilter(undefined);
                  setDocumentFilter(undefined);
                }}
              >
                <X className="w-3 h-3" />
              </button>
            </span>
          )}
        </div>
      </div>

      {/* Chat Messages Stream */}
      <div className="flex-1 overflow-y-auto px-4 sm:px-6 py-6 space-y-5">
        {loadingHistory ? (
          <div className="py-16 flex items-center justify-center gap-2 text-xs text-zinc-500">
            <Loader2 className="w-4 h-4 animate-spin text-teal-600" />
            <span>{t('Loading thread...', 'Chargement de la conversation...', 'جاري التحميل...')}</span>
          </div>
        ) : messages.length === 0 ? (
          <div className="max-w-2xl mx-auto py-8 text-center space-y-6">
            <div className="w-11 h-11 mx-auto rounded-lg bg-teal-50 dark:bg-teal-950/60 border border-teal-200 dark:border-teal-800 text-teal-700 dark:text-teal-300 flex items-center justify-center">
              <MessageSquare className="w-5 h-5" />
            </div>

            <div className="space-y-1.5">
              <h1 className="text-xl font-bold text-zinc-900 dark:text-zinc-100">
                {t(
                  'MediRAG — Multilingual Pharmaceutical Assistant',
                  'MediRAG — Assistant Pharmaceutique Multilingue',
                  'MediRAG — المساعد الدوائي متعدد اللغات'
                )}
              </h1>
              <p className="text-xs sm:text-sm text-zinc-500 dark:text-zinc-400">
                {t(
                  'Ask in French, English, or Arabic. MediRAG automatically responds in your language while preserving verbatim source citations, sections, and page numbers.',
                  'Posez votre question en français, anglais ou arabe. MediRAG répond automatiquement dans votre langue avec citations exactes, sections et numéros de page.',
                  'اطرح سؤالك بالعربية أو الفرنسية أو الإنجليزية، وسيجيبك النظام بنفس اللغة مع توثيق المصادر والأقسام وأرقام الصفحات.'
                )}
              </p>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 text-start">
              {starterPrompts.map((prompt, idx) => {
                const rtlPrompt = isArabicText(prompt);
                return (
                  <button
                    key={idx}
                    type="button"
                    dir={rtlPrompt ? 'rtl' : 'ltr'}
                    onClick={() => sendQuestion(prompt)}
                    className={`p-3.5 rounded-lg border border-zinc-200 dark:border-zinc-800 bg-[#FAFAFA] dark:bg-[#09090B] hover:border-teal-600 dark:hover:border-teal-500 text-xs font-medium text-zinc-800 dark:text-zinc-200 transition-colors ${
                      rtlPrompt ? 'text-right' : 'text-left'
                    }`}
                  >
                    {prompt}
                  </button>
                );
              })}
            </div>
          </div>
        ) : (
          <div className="max-w-3xl mx-auto space-y-5">
            {messages.map((msg) => {
              const msgRtl = isArabicText(msg.content);
              return (
                <div
                  key={msg.id}
                  className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
                >
                  {msg.role === 'user' ? (
                    <div
                      dir={msgRtl ? 'rtl' : undefined}
                      className={`max-w-xl rounded-lg bg-zinc-900 dark:bg-teal-700 text-white px-4 py-2.5 text-sm ${
                        msgRtl ? 'text-right' : ''
                      }`}
                    >
                      <p className="whitespace-pre-wrap">{msg.content}</p>
                    </div>
                  ) : (
                    <div className="w-full rounded-lg bg-white dark:bg-[#09090B] border border-zinc-200 dark:border-zinc-800 p-4 space-y-3">
                      {/* Response Provenance & Confidence Strip */}
                      <div className="flex flex-wrap items-center justify-between gap-2 pb-2 border-b border-zinc-100 dark:border-zinc-800/80 text-[11px] font-mono">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <CheckCircle2 className="w-3.5 h-3.5 text-teal-600 dark:text-teal-400" />
                          <span className="font-semibold uppercase text-zinc-700 dark:text-zinc-300">
                            {msg.retrieval_quality || 'grounded'}
                          </span>
                          {typeof msg.confidence_score === 'number' && (
                            <span className="px-1.5 py-0.2 rounded bg-emerald-50 text-emerald-700 border border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800">
                              {Math.round(msg.confidence_score * 100)}%
                            </span>
                          )}
                          {msg.detected_language && (
                            <span className="px-1.5 py-0.2 rounded bg-zinc-100 dark:bg-zinc-800 text-zinc-600 dark:text-zinc-300">
                              Answer: {msg.detected_language.toUpperCase()}
                            </span>
                          )}
                        </div>

                        <span className="inline-flex items-center gap-1 text-zinc-400">
                          <Globe className="w-3 h-3" />
                          Source Doc: {(msg.original_source_language || 'en').toUpperCase()}
                        </span>
                      </div>

                      {renderSafetyFlags(msg.safety_flags, msg.missing_information_notice)}
                      <MarkdownRenderer content={msg.content} />
                      <PipelineTraceCard
                        trace={msg.pipeline_trace}
                        latencyMs={msg.latency_ms}
                        confidenceScore={msg.confidence_score}
                        citationsCount={msg.citations?.length ?? 0}
                      />
                      <CitationDrawer
                        citations={msg.citations}
                        responseLanguage={msg.detected_language}
                      />
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}

        {sending && (
          <div className="max-w-3xl mx-auto flex items-center gap-2 text-xs text-zinc-500">
            <Loader2 className="w-4 h-4 animate-spin text-teal-600" />
            <span>
              {t(
                'Retrieving verified passages (BGE-M3 + BM25 + Reranker) & synthesizing grounded answer...',
                'Recherche hybride dans les notices vérifiées et génération de la réponse sourcée...',
                'جاري استرجاع المقاطع الموثقة وتوليد الإجابة...'
              )}
            </span>
          </div>
        )}

        {error && (
          <div className="max-w-3xl mx-auto rounded-md bg-red-50 border border-red-200 p-3 text-xs text-red-700">
            {error}
          </div>
        )}

        <div ref={bottomRef} />
      </div>

      {/* Suggested Follow-Ups */}
      {followUps.length > 0 && !sending && (
        <div className="px-4 py-2 border-t border-zinc-100 dark:border-zinc-800 bg-[#FAFAFA] dark:bg-[#09090B]">
          <div className="max-w-3xl mx-auto flex flex-wrap gap-1.5">
            {followUps.map((q, idx) => (
              <button
                key={idx}
                type="button"
                onClick={() => sendQuestion(q)}
                className="text-xs px-2.5 py-1 rounded-md border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-[#121215] hover:border-teal-600 text-zinc-700 dark:text-zinc-300 transition-colors"
              >
                {q}
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Composer */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          sendQuestion();
        }}
        className="p-3.5 border-t border-zinc-200 dark:border-zinc-800 bg-white dark:bg-[#121215]"
      >
        <div className="max-w-3xl mx-auto flex items-center gap-2">
          <input
            type="text"
            dir={inputIsRtl ? 'rtl' : undefined}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            disabled={sending}
            placeholder={t(
              'Ask in English, French, or Arabic (indications, dosage, interactions, warnings)...',
              'Posez votre question en français, anglais ou arabe (indications, posologie, interactions)...',
              'اطرح سؤالك بالعربية أو الفرنسية أو الإنجليزية...'
            )}
            className={`flex-1 px-3.5 py-2.5 rounded-md border border-zinc-200 dark:border-zinc-800 bg-[#FAFAFA] dark:bg-[#09090B] text-sm focus:outline-none focus:border-teal-600 ${
              inputIsRtl ? 'text-right' : ''
            }`}
          />
          <button
            type="submit"
            disabled={sending || !input.trim()}
            className="px-4 py-2.5 rounded-md bg-teal-600 hover:bg-teal-700 text-white font-semibold text-xs sm:text-sm inline-flex items-center gap-2 disabled:opacity-50 transition-colors"
          >
            {sending ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
            <span>{t('Send', 'Envoyer', 'إرسال')}</span>
          </button>
        </div>
      </form>
    </div>
  );
};
