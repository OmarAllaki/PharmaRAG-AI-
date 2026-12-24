import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  BarChart3,
  CheckCircle2,
  CloudDownload,
  Cpu,
  Database,
  FileText,
  History,
  Loader2,
  MessageSquare,
  Pill,
  Search,
} from 'lucide-react';
import { StatCard } from '../components/StatCard';
import { useApp } from '../context/AppContext';
import { apiClient } from '../services/api';
import type {
  AdminDashboardStats,
  ConversationSummary,
  DocumentBrief,
  EvaluationBenchmarkResponse,
  IngestionStatusResponse,
  Medication,
  OpenFDASyncResponse,
} from '../types';

export const DashboardPage: React.FC = () => {
  const { recentSearches, t } = useApp();

  const [medicines, setMedicines] = useState<Medication[]>([]);
  const [documents, setDocuments] = useState<DocumentBrief[]>([]);
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [ingestionStatus, setIngestionStatus] = useState<IngestionStatusResponse | null>(null);
  const [adminStats, setAdminStats] = useState<AdminDashboardStats | null>(null);
  const [latestEval, setLatestEval] = useState<EvaluationBenchmarkResponse | null>(null);

  const [loading, setLoading] = useState<boolean>(true);
  const [syncing, setSyncing] = useState<boolean>(false);
  const [syncNotice, setSyncNotice] = useState<OpenFDASyncResponse | null>(null);

  const loadDashboard = () => {
    setLoading(true);
    Promise.allSettled([
      apiClient.getMedicines(),
      apiClient.listDocuments(),
      apiClient.listConversations(),
      apiClient.getIngestionStatus(),
      apiClient.getAdminStats(),
      apiClient.getLatestEvaluation(),
    ])
      .then(([medsRes, docsRes, convRes, ingRes, statsRes, evalRes]) => {
        if (medsRes.status === 'fulfilled') setMedicines(medsRes.value);
        if (docsRes.status === 'fulfilled') setDocuments(docsRes.value);
        if (convRes.status === 'fulfilled') setConversations(convRes.value);
        if (ingRes.status === 'fulfilled') setIngestionStatus(ingRes.value);
        if (statsRes.status === 'fulfilled') setAdminStats(statsRes.value);
        if (evalRes.status === 'fulfilled') setLatestEval(evalRes.value);
      })
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadDashboard();
  }, []);

  const handleQuickIngest = async () => {
    setSyncing(true);
    setSyncNotice(null);
    try {
      const res = await apiClient.startIngestion({ limit: 3, skip: 0 });
      setSyncNotice(res);
      loadDashboard();
    } catch {
      // handled silently on dashboard quick button
    } finally {
      setSyncing(false);
    }
  };

  const totalMedicines =
    ingestionStatus?.total_medicines ??
    ingestionStatus?.total_medications ??
    medicines.length;

  const totalDocuments =
    ingestionStatus?.total_documents ??
    adminStats?.total_documents ??
    documents.length;

  const totalChunks =
    ingestionStatus?.total_chunks ??
    adminStats?.total_chunks ??
    documents.reduce((acc, d) => acc + (d.chunk_count || 0), 0);

  const uploadedPdfs =
    ingestionStatus?.uploaded_pdfs ??
    ingestionStatus?.uploaded_pdf_documents ??
    documents.filter((d) => d.kb_type === 'uploaded_pdf' || d.source_authority === 'LEAFLET')
      .length;

  const ollamaInfo =
    ingestionStatus?.ollama_status ||
    ingestionStatus?.generation_mode ||
    'llama3 (grounded fallback ready)';

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <span className="font-mono text-[10px] font-semibold uppercase tracking-widest text-teal-600 dark:text-teal-400">
            {t('OPERATIONAL OVERVIEW', 'TABLEAU DE BORD OPÉRATIONNEL', 'نظرة تشغيلية عامة')}
          </span>
          <h1 className="text-2xl font-bold text-zinc-900 dark:text-zinc-100 mt-0.5">
            {t('MediRAG Dashboard', 'Tableau de Bord MediRAG', 'لوحة تحكم MediRAG')}
          </h1>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Link
            to="/chat"
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-md bg-zinc-900 hover:bg-zinc-800 dark:bg-teal-600 dark:hover:bg-teal-500 text-white text-xs font-semibold transition-colors"
          >
            <MessageSquare className="w-3.5 h-3.5" />
            <span>{t('New Pharmaceutical Chat', 'Nouveau Chat IA', 'محادثة جديدة')}</span>
          </Link>

          <Link
            to="/documents"
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-md border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-[#121215] hover:border-teal-600 text-xs font-semibold transition-colors"
          >
            <FileText className="w-3.5 h-3.5 text-teal-600" />
            <span>{t('Analyze PDF Leaflet', 'Analyser un PDF', 'تحليل ملف PDF')}</span>
          </Link>
        </div>
      </div>

      {/* Section 10 KPI Grid */}
      {loading ? (
        <div className="py-12 flex items-center justify-center gap-2 text-xs text-zinc-500">
          <Loader2 className="w-4 h-4 animate-spin text-teal-600" />
          <span>{t('Loading operational metrics...', 'Chargement des métriques...', 'جاري التحميل...')}</span>
        </div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <StatCard
            label={t('Total Indexed Medicines', 'Médicaments OpenFDA Indexés', 'إجمالي الأدوية المفهرسة')}
            value={totalMedicines}
            subtitle="Official US OpenFDA SPL"
            icon={Pill}
            accent="teal"
          />
          <StatCard
            label={t('Total Indexed Documents', 'Documents & Notices Indexés', 'إجمالي الوثائق المفهرسة')}
            value={totalDocuments}
            subtitle={`${uploadedPdfs} ${t('uploaded PDFs', 'PDF utilisateur', 'ملفات PDF مرفوعة')}`}
            icon={FileText}
            accent="zinc"
          />
          <StatCard
            label={t('Vector Chunks (pgvector)', 'Chunks Vectoriels (pgvector)', 'المقاطع المتجهة')}
            value={totalChunks}
            subtitle={String(ingestionStatus?.embedding_model || 'BAAI/bge-m3')}
            icon={Database}
            accent="emerald"
          />
          <StatCard
            label={t('RAG Recall@K / MRR', 'Qualité RAG (Recall@K / MRR)', 'دقة الاسترجاع')}
            value={
              latestEval
                ? `${Math.round(latestEval.recall_at_k * 100)}% / ${latestEval.mrr.toFixed(2)}`
                : t('Ready', 'Prêt', 'جاهز')
            }
            subtitle={
              latestEval
                ? `Faithfulness: ${Math.round(latestEval.answer_faithfulness * 100)}%`
                : t('Run benchmark in Settings', 'Lancer dans Paramètres', 'التقييم في الإعدادات')
            }
            icon={BarChart3}
            accent="amber"
          />
        </div>
      )}

      {/* Dataset Ingestion & Runtime Status Strip */}
      <section className="rounded-lg bg-white dark:bg-[#121215] border border-zinc-200 dark:border-zinc-800 p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="space-y-0.5">
            <h2 className="text-sm font-bold text-zinc-900 dark:text-zinc-100 flex items-center gap-2">
              <Cpu className="w-4 h-4 text-teal-600" />
              <span>
                {t(
                  'Dataset Ingestion & LLM Runtime Status',
                  'État d’Ingestion OpenFDA & Runtime Ollama / BGE',
                  'حالة قاعدة البيانات ونموذج Ollama Llama 3'
                )}
              </span>
            </h2>
            <p className="text-xs text-zinc-500">
              {t(
                'Live status of OpenFDA drug corpus, PostgreSQL/pgvector index, and local Ollama Llama 3 engine.',
                'Statut en direct du corpus OpenFDA, de l’index vectoriel et du générateur local Ollama Llama 3.',
                'الحالة الحية لقاعدة بيانات OpenFDA ومحرك Ollama Llama 3.'
              )}
            </p>
          </div>

          <button
            type="button"
            disabled={syncing}
            onClick={handleQuickIngest}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-md bg-teal-600 hover:bg-teal-700 text-white text-xs font-semibold disabled:opacity-50 transition-colors"
          >
            {syncing ? (
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
            ) : (
              <CloudDownload className="w-3.5 h-3.5" />
            )}
            <span>
              {t('Sync Batch from OpenFDA', 'Synchroniser un lot OpenFDA', 'تحديث من OpenFDA')}
            </span>
          </button>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
          <div className="rounded-md bg-[#FAFAFA] dark:bg-[#09090B] border border-zinc-200 dark:border-zinc-800 p-3">
            <span className="text-zinc-400 font-mono text-[10px] uppercase block">
              OPENFDA CORPUS
            </span>
            <p className="font-semibold text-zinc-900 dark:text-zinc-100 mt-1 flex items-center gap-1.5">
              <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
              <span>{totalMedicines} Official US FDA Notices Ready</span>
            </p>
          </div>

          <div className="rounded-md bg-[#FAFAFA] dark:bg-[#09090B] border border-zinc-200 dark:border-zinc-800 p-3">
            <span className="text-zinc-400 font-mono text-[10px] uppercase block">
              LLM GENERATOR (OLLAMA)
            </span>
            <p className="font-mono text-zinc-900 dark:text-zinc-100 mt-1 truncate">
              {String(ingestionStatus?.ollama_model || 'llama3')} · {String(ollamaInfo)}
            </p>
          </div>

          <div className="rounded-md bg-[#FAFAFA] dark:bg-[#09090B] border border-zinc-200 dark:border-zinc-800 p-3">
            <span className="text-zinc-400 font-mono text-[10px] uppercase block">
              EMBEDDINGS & RERANKER
            </span>
            <p className="font-mono text-zinc-900 dark:text-zinc-100 mt-1 truncate">
              {String(ingestionStatus?.embedding_model || 'BAAI/bge-m3')} +{' '}
              {String(ingestionStatus?.reranker_model || 'bge-reranker-v2-m3')}
            </p>
          </div>
        </div>

        {syncNotice && (
          <div className="rounded-md bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 px-3.5 py-2 text-xs text-emerald-800 dark:text-emerald-200 font-mono">
            OpenFDA Sync OK: fetched={syncNotice.fetched_count}, indexed={syncNotice.indexed_count}
          </div>
        )}
      </section>

      {/* Recent Searches & Recent Conversations (Section 10 Required Panels) */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        {/* Recent Searches */}
        <section className="rounded-lg bg-white dark:bg-[#121215] border border-zinc-200 dark:border-zinc-800 p-5 space-y-3.5">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-bold text-zinc-900 dark:text-zinc-100 flex items-center gap-2">
              <Search className="w-4 h-4 text-teal-600" />
              <span>{t('Recent Medicine Searches', 'Recherches Récentes', 'عمليات البحث الأخيرة')}</span>
            </h2>
            <Link
              to="/medicines"
              className="text-xs font-semibold text-teal-600 dark:text-teal-400 hover:underline"
            >
              {t('Search Catalog →', 'Catalogue complet →', 'الكتالوج ←')}
            </Link>
          </div>

          <div className="flex flex-wrap gap-2">
            {recentSearches.map((term, idx) => (
              <Link
                key={idx}
                to={`/medicines?q=${encodeURIComponent(term)}`}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md border border-zinc-200 dark:border-zinc-800 bg-[#FAFAFA] dark:bg-[#09090B] hover:border-teal-600 text-xs font-medium text-zinc-800 dark:text-zinc-200 transition-colors"
              >
                <Search className="w-3 h-3 text-zinc-400" />
                <span>{term}</span>
              </Link>
            ))}
          </div>

          {/* Top Sample Indexed Medicines */}
          <div className="pt-2 border-t border-zinc-100 dark:border-zinc-800/80 divide-y divide-zinc-100 dark:divide-zinc-800/80">
            {medicines.slice(0, 4).map((med) => (
              <Link
                key={med.id}
                to={`/medicines/${med.id}`}
                className="py-2 flex items-center justify-between gap-2 text-xs hover:text-teal-600 transition-colors"
              >
                <span className="font-semibold truncate">
                  {med.brand_name}{' '}
                  <span className="font-normal text-zinc-500">({med.generic_name})</span>
                </span>
                <ArrowRight className="w-3.5 h-3.5 text-zinc-400 shrink-0 rtl:rotate-180" />
              </Link>
            ))}
          </div>
        </section>

        {/* Recent Conversations */}
        <section className="rounded-lg bg-white dark:bg-[#121215] border border-zinc-200 dark:border-zinc-800 p-5 space-y-3.5">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-bold text-zinc-900 dark:text-zinc-100 flex items-center gap-2">
              <History className="w-4 h-4 text-teal-600" />
              <span>
                {t('Recent RAG Conversations', 'Conversations Récentes', 'المحادثات الأخيرة')}
              </span>
            </h2>
            <Link
              to="/history"
              className="text-xs font-semibold text-teal-600 dark:text-teal-400 hover:underline"
            >
              {t('All History →', 'Tout l’historique →', 'السجل الكامل ←')}
            </Link>
          </div>

          {conversations.length === 0 ? (
            <div className="rounded-md bg-[#FAFAFA] dark:bg-[#09090B] border border-dashed border-zinc-200 dark:border-zinc-800 p-6 text-center space-y-2">
              <p className="text-xs text-zinc-500">
                {t(
                  'No recent conversations yet. Ask a pharmaceutical question in French, English, or Arabic.',
                  'Aucune conversation récente. Posez une question pharmaceutique en FR, EN ou AR.',
                  'لا توجد محادثات حديثة بعد. ابدأ سؤالاً دوائياً الآن.'
                )}
              </p>
              <Link
                to="/chat"
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md bg-teal-600 text-white text-xs font-semibold"
              >
                <MessageSquare className="w-3.5 h-3.5" />
                <span>{t('Start Chat', 'Démarrer un Chat', 'بدء محادثة')}</span>
              </Link>
            </div>
          ) : (
            <div className="divide-y divide-zinc-100 dark:divide-zinc-800">
              {conversations.slice(0, 5).map((conv) => (
                <Link
                  key={conv.id}
                  to={`/chat/${conv.id}`}
                  className="py-2.5 flex items-center justify-between gap-3 hover:bg-zinc-50 dark:hover:bg-zinc-900/50 px-2 -mx-2 rounded transition-colors"
                >
                  <div className="min-w-0">
                    <p className="text-xs font-semibold text-zinc-900 dark:text-zinc-100 truncate">
                      {conv.title}
                    </p>
                    <p className="text-[11px] text-zinc-500 truncate">{conv.last_message_preview}</p>
                  </div>
                  <span className="font-mono text-[10px] uppercase px-1.5 py-0.5 rounded bg-zinc-100 dark:bg-zinc-800 text-zinc-500 shrink-0">
                    {conv.language}
                  </span>
                </Link>
              ))}
            </div>
          )}
        </section>
      </div>
    </div>
  );
};
