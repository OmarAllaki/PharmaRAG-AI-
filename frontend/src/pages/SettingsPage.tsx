import React, { useEffect, useState } from 'react';
import {
  BarChart3,
  BookOpenCheck,
  CheckCircle2,
  CloudDownload,
  Cpu,
  Gauge,
  Globe,
  Loader2,
  Moon,
  Play,
  Settings,
  ShieldCheck,
  Sun,
  Target,
  XCircle,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { StatCard } from '../components/StatCard';
import { useApp } from '../context/AppContext';
import { useEvaluation } from '../hooks/useEvaluation';
import { apiClient } from '../services/api';
import type {
  IngestionStatusResponse,
  Language,
  OpenFDASyncResponse,
  RetrievalMode,
} from '../types';

export const SettingsPage: React.FC = () => {
  const {
    user,
    darkMode,
    setDarkMode,
    language,
    setLanguage,
    defaultRetrievalMode,
    setDefaultRetrievalMode,
    activateDemoSession,
    t,
  } = useApp();

  const { benchmark, k, setK, running, error: evalError, runBenchmark } = useEvaluation(
    Boolean(user),
    () => activateDemoSession('admin')
  );

  const [ingestionStatus, setIngestionStatus] = useState<IngestionStatusResponse | null>(null);
  const [fdaQuery, setFdaQuery] = useState<string>('loratadine');
  const [fdaLimit, setFdaLimit] = useState<number>(3);
  const [fdaSkip, setFdaSkip] = useState<number>(0);
  const [syncing, setSyncing] = useState<boolean>(false);
  const [syncResult, setSyncResult] = useState<OpenFDASyncResponse | null>(null);
  const [syncError, setSyncError] = useState<string | null>(null);

  const refreshStatus = () => {
    apiClient
      .getIngestionStatus()
      .then(setIngestionStatus)
      .catch(() => {});
  };

  useEffect(() => {
    refreshStatus();
  }, []);

  const handleStartIngestion = async (e: React.FormEvent) => {
    e.preventDefault();
    setSyncing(true);
    setSyncError(null);
    setSyncResult(null);
    try {
      if (!user) {
        await activateDemoSession('admin');
      }
      const res = await apiClient.startIngestion({
        query: fdaQuery.trim() || null,
        limit: fdaLimit,
        skip: fdaSkip,
      });
      setSyncResult(res);
      refreshStatus();
    } catch (err) {
      setSyncError(err instanceof Error ? err.message : 'OpenFDA ingestion failed');
    } finally {
      setSyncing(false);
    }
  };

  const relevanceScore = benchmark?.answer_relevance ?? benchmark?.precision_at_k ?? 1;

  const chartData = benchmark
    ? [
        { metric: `Recall@${benchmark.k}`, score: Math.round(benchmark.recall_at_k * 100) },
        { metric: 'MRR', score: Math.round(benchmark.mrr * 100) },
        {
          metric: t('Faithfulness', 'Fidélité', 'الموثوقية'),
          score: Math.round(benchmark.answer_faithfulness * 100),
        },
        {
          metric: t('Relevance', 'Pertinence', 'الصلة'),
          score: Math.round(relevanceScore * 100),
        },
        {
          metric: t('Citations', 'Citations', 'التوثيق'),
          score: Math.round(benchmark.citation_correctness * 100),
        },
      ]
    : [];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <span className="font-mono text-[10px] font-semibold uppercase tracking-widest text-teal-600 dark:text-teal-400">
          {t('SYSTEM CONFIGURATION & EVALUATION', 'PARAMÈTRES, RUNTIME OLLAMA & ÉVALUATION', 'الإعدادات وتقييم النظام')}
        </span>
        <h1 className="text-2xl font-bold text-zinc-900 dark:text-zinc-100 mt-0.5 flex items-center gap-2">
          <Settings className="w-5 h-5 text-teal-600" />
          <span>
            {t('Settings, Runtime & RAG Evaluation', 'Paramètres, Runtime & Évaluation RAG', 'الإعدادات وتقييم RAG')}
          </span>
        </h1>
      </div>

      {/* Section 1: Workspace Preferences (Language FR/EN/AR, Theme, Default Retrieval Mode) */}
      <section className="rounded-lg bg-white dark:bg-[#121215] border border-zinc-200 dark:border-zinc-800 p-6 space-y-4">
        <h2 className="text-sm font-bold text-zinc-900 dark:text-zinc-100">
          {t('Interface & Retrieval Preferences', 'Préférences d’Interface & de Recherche', 'تفضيلات الواجهة والبحث')}
        </h2>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
          {/* Language */}
          <div className="rounded-md bg-[#FAFAFA] dark:bg-[#09090B] border border-zinc-200 dark:border-zinc-800 p-3.5 space-y-2">
            <span className="font-semibold text-zinc-700 dark:text-zinc-300 flex items-center gap-1.5">
              <Globe className="w-3.5 h-3.5 text-teal-600" />
              {t('Interface Language (RTL Ready)', 'Langue de l’interface', 'لغة الواجهة')}
            </span>
            <div className="grid grid-cols-3 gap-1.5">
              {(
                [
                  { id: 'fr', label: 'Français' },
                  { id: 'en', label: 'English' },
                  { id: 'ar', label: 'العربية' },
                ] as { id: Language; label: string }[]
              ).map((item) => (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setLanguage(item.id)}
                  className={`py-1.5 rounded border font-semibold transition-colors ${
                    language === item.id
                      ? 'bg-zinc-900 text-white border-zinc-900 dark:bg-teal-600 dark:border-teal-600'
                      : 'bg-white dark:bg-[#121215] border-zinc-200 dark:border-zinc-800'
                  }`}
                >
                  {item.label}
                </button>
              ))}
            </div>
          </div>

          {/* Theme */}
          <div className="rounded-md bg-[#FAFAFA] dark:bg-[#09090B] border border-zinc-200 dark:border-zinc-800 p-3.5 space-y-2">
            <span className="font-semibold text-zinc-700 dark:text-zinc-300 block">
              {t('Appearance Theme', 'Thème visuel', 'المظهر')}
            </span>
            <div className="grid grid-cols-2 gap-1.5">
              <button
                type="button"
                onClick={() => setDarkMode(false)}
                className={`py-1.5 rounded border font-semibold inline-flex items-center justify-center gap-1.5 ${
                  !darkMode
                    ? 'bg-zinc-900 text-white border-zinc-900'
                    : 'bg-white dark:bg-[#121215] border-zinc-200 dark:border-zinc-800'
                }`}
              >
                <Sun className="w-3.5 h-3.5" />
                <span>{t('Light', 'Clair', 'فاتح')}</span>
              </button>
              <button
                type="button"
                onClick={() => setDarkMode(true)}
                className={`py-1.5 rounded border font-semibold inline-flex items-center justify-center gap-1.5 ${
                  darkMode
                    ? 'bg-teal-600 text-white border-teal-600'
                    : 'bg-white dark:bg-[#121215] border-zinc-200 dark:border-zinc-800'
                }`}
              >
                <Moon className="w-3.5 h-3.5" />
                <span>{t('Dark Obsidian', 'Sombre', 'داكن')}</span>
              </button>
            </div>
          </div>

          {/* Default Retrieval Strategy */}
          <div className="rounded-md bg-[#FAFAFA] dark:bg-[#09090B] border border-zinc-200 dark:border-zinc-800 p-3.5 space-y-2">
            <span className="font-semibold text-zinc-700 dark:text-zinc-300 block">
              {t('Default RAG Retrieval Mode', 'Stratégie RAG par défaut', 'وضع البحث الافتراضي')}
            </span>
            <select
              value={defaultRetrievalMode}
              onChange={(e) => setDefaultRetrievalMode(e.target.value as RetrievalMode)}
              className="w-full px-3 py-1.5 rounded border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-[#121215] font-medium"
            >
              <option value="hybrid">Hybrid (Vector + BM25 + Reranker)</option>
              <option value="semantic">Semantic Vector Only (BGE-M3)</option>
              <option value="keyword">BM25 Keyword Only</option>
            </select>
          </div>
        </div>
      </section>

      {/* Section 2: Ollama Llama 3 Runtime & Live OpenFDA Ingestion (/api/ingestion/start) */}
      <section className="rounded-lg bg-white dark:bg-[#121215] border border-zinc-200 dark:border-zinc-800 p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-bold text-zinc-900 dark:text-zinc-100 flex items-center gap-2">
              <Cpu className="w-4 h-4 text-teal-600" />
              <span>
                {t(
                  'Ollama Llama 3 Runtime & Live OpenFDA Ingestion',
                  'Runtime Ollama Llama 3 & Ingestion Live OpenFDA',
                  'حالة Ollama Llama 3 والمزامنة الحية مع OpenFDA'
                )}
              </span>
            </h2>
            <p className="text-xs text-zinc-500 mt-0.5">
              {t(
                'Trigger paginated live ingestion from https://api.fda.gov/drug/label.json (POST /api/ingestion/start).',
                'Lancez une synchronisation paginée en direct depuis https://api.fda.gov/drug/label.json (POST /api/ingestion/start).',
                'مزامنة حية من واجهة OpenFDA الرسمية.'
              )}
            </p>
          </div>
        </div>

        <div
          dir="ltr"
          className="grid grid-cols-1 sm:grid-cols-4 gap-3 font-mono text-xs text-left"
        >
          <div className="rounded bg-[#FAFAFA] dark:bg-[#09090B] border border-zinc-200 dark:border-zinc-800 p-3">
            <span className="text-[10px] text-zinc-400 block">OLLAMA MODEL</span>
            <strong className="text-zinc-900 dark:text-zinc-100">
              {String(ingestionStatus?.ollama_model || 'llama3')}
            </strong>
            <span className="block text-[10px] text-teal-600 mt-0.5 truncate">
              {String(ingestionStatus?.ollama_status || 'auto-fallback enabled')}
            </span>
          </div>
          <div className="rounded bg-[#FAFAFA] dark:bg-[#09090B] border border-zinc-200 dark:border-zinc-800 p-3">
            <span className="text-[10px] text-zinc-400 block">EMBEDDING MODEL</span>
            <strong className="text-zinc-900 dark:text-zinc-100 truncate block">
              {String(ingestionStatus?.embedding_model || 'BAAI/bge-m3')}
            </strong>
          </div>
          <div className="rounded bg-[#FAFAFA] dark:bg-[#09090B] border border-zinc-200 dark:border-zinc-800 p-3">
            <span className="text-[10px] text-zinc-400 block">RERANKER MODEL</span>
            <strong className="text-zinc-900 dark:text-zinc-100 truncate block">
              {String(ingestionStatus?.reranker_model || 'BAAI/bge-reranker-v2-m3')}
            </strong>
          </div>
          <div className="rounded bg-[#FAFAFA] dark:bg-[#09090B] border border-zinc-200 dark:border-zinc-800 p-3">
            <span className="text-[10px] text-zinc-400 block">INDEXED CORPUS</span>
            <strong className="text-zinc-900 dark:text-zinc-100">
              {ingestionStatus?.total_medicines ?? ingestionStatus?.total_medications ?? '200+'}{' '}
              meds · {ingestionStatus?.total_chunks ?? '—'} chunks
            </strong>
          </div>
        </div>

        <form
          onSubmit={handleStartIngestion}
          className="grid grid-cols-1 sm:grid-cols-4 gap-3 items-end pt-1"
        >
          <div className="sm:col-span-2">
            <label className="block text-xs font-semibold mb-1">
              {t('OpenFDA Drug Search Term', 'Terme de recherche OpenFDA', 'كلمة البحث في OpenFDA')}
            </label>
            <input
              type="text"
              value={fdaQuery}
              onChange={(e) => setFdaQuery(e.target.value)}
              placeholder="e.g., loratadine, naproxen, famotidine..."
              className="w-full px-3 py-2 rounded-md border border-zinc-200 dark:border-zinc-800 bg-[#FAFAFA] dark:bg-[#09090B] font-mono text-xs"
            />
          </div>

          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="block text-xs font-semibold mb-1">Limit</label>
              <input
                type="number"
                min={1}
                max={25}
                value={fdaLimit}
                onChange={(e) => setFdaLimit(Number(e.target.value))}
                className="w-full px-3 py-2 rounded-md border border-zinc-200 dark:border-zinc-800 bg-[#FAFAFA] dark:bg-[#09090B] font-mono text-xs"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Skip</label>
              <input
                type="number"
                min={0}
                max={500}
                value={fdaSkip}
                onChange={(e) => setFdaSkip(Number(e.target.value))}
                className="w-full px-3 py-2 rounded-md border border-zinc-200 dark:border-zinc-800 bg-[#FAFAFA] dark:bg-[#09090B] font-mono text-xs"
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={syncing}
            className="py-2 px-4 rounded-md bg-zinc-900 hover:bg-zinc-800 dark:bg-teal-600 dark:hover:bg-teal-500 text-white text-xs font-semibold inline-flex items-center justify-center gap-2 disabled:opacity-50 transition-colors h-[34px]"
          >
            {syncing ? (
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
            ) : (
              <CloudDownload className="w-3.5 h-3.5" />
            )}
            <span>{t('Start OpenFDA Sync', 'Lancer Sync OpenFDA', 'بدء المزامنة')}</span>
          </button>
        </form>

        {syncError && (
          <div className="rounded-md bg-red-50 border border-red-200 p-3 text-xs text-red-700">
            {syncError}
          </div>
        )}

        {syncResult && (
          <div className="rounded-md bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 p-3 text-xs text-emerald-900 dark:text-emerald-200 font-mono">
            Fetched: {syncResult.fetched_count} · Indexed: {syncResult.indexed_count} ·{' '}
            {syncResult.medications.join(', ')}
          </div>
        )}
      </section>

      {/* Section 3: Quantitative RAG Evaluation Benchmark (Recall@K, MRR, Faithfulness, Answer Relevance) */}
      <section className="rounded-lg bg-white dark:bg-[#121215] border border-zinc-200 dark:border-zinc-800 p-6 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-bold text-zinc-900 dark:text-zinc-100 flex items-center gap-2">
              <BarChart3 className="w-4 h-4 text-teal-600" />
              <span>
                {t(
                  'RAG Pipeline Evaluation Benchmark (Recall@K, MRR, Faithfulness, Answer Relevance)',
                  'Évaluation Quantitative du RAG (Recall@K, MRR, Faithfulness, Pertinence)',
                  'تقييم أداء نظام RAG (Recall@K، MRR، الموثوقية، الصلة)'
                )}
              </span>
            </h2>
            <p className="text-xs text-zinc-500 mt-0.5">
              {t(
                'Evaluates retrieval and grounded answer quality on a held-out ground-truth OpenFDA test suite.',
                'Mesure la précision documentaire et la fidélité sur un jeu de test OpenFDA indépendant.',
                'قياس دقة الاسترجاع وموثوقية الإجابات على مجموعة اختبار مستقلة.'
              )}
            </p>
          </div>

          <div className="flex items-center gap-2">
            <select
              value={k}
              onChange={(e) => setK(Number(e.target.value))}
              disabled={running}
              className="px-2.5 py-2 rounded-md border border-zinc-200 dark:border-zinc-800 bg-[#FAFAFA] dark:bg-[#09090B] font-mono text-xs font-semibold"
            >
              <option value={3}>K = 3</option>
              <option value={5}>K = 5</option>
              <option value={10}>K = 10</option>
            </select>

            <button
              type="button"
              disabled={running}
              onClick={() => runBenchmark(k)}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-md bg-teal-600 hover:bg-teal-700 text-white text-xs font-semibold disabled:opacity-50 transition-colors"
            >
              {running ? (
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
              ) : (
                <Play className="w-3.5 h-3.5" />
              )}
              <span>
                {running
                  ? t('Evaluating...', 'Évaluation...', 'جاري التقييم...')
                  : t(`Run Evaluation (K=${k})`, `Lancer l’Évaluation (K=${k})`, `تشغيل التقييم (K=${k})`)}
              </span>
            </button>
          </div>
        </div>

        {evalError && (
          <div className="rounded-md bg-red-50 border border-red-200 p-3 text-xs text-red-700">
            {evalError}
          </div>
        )}

        {benchmark && (
          <div className="space-y-5">
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
              <StatCard
                label={`Recall@${benchmark.k}`}
                value={`${Math.round(benchmark.recall_at_k * 100)}%`}
                subtitle={`${benchmark.total_questions} test queries`}
                icon={Target}
                accent="teal"
              />
              <StatCard
                label="Mean Reciprocal Rank (MRR)"
                value={benchmark.mrr.toFixed(3)}
                subtitle={`${Math.round(benchmark.mrr * 100)}% first-rank accuracy`}
                icon={BookOpenCheck}
                accent="emerald"
              />
              <StatCard
                label={t('Answer Faithfulness', 'Fidélité (Faithfulness)', 'موثوقية الإجابة')}
                value={`${Math.round(benchmark.answer_faithfulness * 100)}%`}
                subtitle="Grounded dosages & trap refusals"
                icon={ShieldCheck}
                accent="emerald"
              />
              <StatCard
                label={t('Answer Relevance', 'Pertinence (Answer Relevance)', 'صلة الإجابة بالسؤال')}
                value={`${Math.round(relevanceScore * 100)}%`}
                subtitle={`Precision@${benchmark.k}: ${Math.round(benchmark.precision_at_k * 100)}%`}
                icon={CheckCircle2}
                accent="teal"
              />
              <StatCard
                label={t('Citation Correctness', 'Exactitude des Citations', 'دقة التوثيق')}
                value={`${Math.round(benchmark.citation_correctness * 100)}%`}
                subtitle={benchmark.reranker_model}
                icon={BarChart3}
                accent="zinc"
              />
              <StatCard
                label={t('Avg Latency', 'Latence Moyenne', 'متوسط زمن الاستجابة')}
                value={`${Math.round(benchmark.avg_latency_ms)} ms`}
                subtitle={benchmark.embedding_model}
                icon={Gauge}
                accent="amber"
              />
            </div>

            <div className="h-60 rounded-md border border-zinc-200 dark:border-zinc-800 p-4 bg-[#FAFAFA] dark:bg-[#09090B]">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData}>
                  <CartesianGrid
                    strokeDasharray="3 3"
                    stroke={darkMode ? '#27272a' : '#e4e4e7'}
                  />
                  <XAxis dataKey="metric" tick={{ fontSize: 11 }} />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} unit="%" />
                  <Tooltip />
                  <Bar dataKey="score" fill="#0D9488" radius={[4, 4, 0, 0]} name="Score (%)" />
                </BarChart>
              </ResponsiveContainer>
            </div>

            <div className="overflow-x-auto border border-zinc-200 dark:border-zinc-800 rounded-md">
              <table className="w-full text-xs text-start">
                <thead>
                  <tr className="bg-[#FAFAFA] dark:bg-[#09090B] border-b border-zinc-200 dark:border-zinc-800 font-mono text-[10px] text-zinc-500">
                    <th className="py-2.5 px-3 text-start">#</th>
                    <th className="py-2.5 px-3 text-start">Question</th>
                    <th className="py-2.5 px-3 text-start">Target / Section</th>
                    <th className="py-2.5 px-3 text-end">R@{benchmark.k}</th>
                    <th className="py-2.5 px-3 text-end">RR</th>
                    <th className="py-2.5 px-3 text-end">Faith.</th>
                    <th className="py-2.5 px-3 text-end">Rel.</th>
                    <th className="py-2.5 px-3 text-center">Cit.</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-zinc-100 dark:divide-zinc-800">
                  {benchmark.results.map((item) => (
                    <tr key={item.id} className="align-top">
                      <td className="py-2.5 px-3 font-mono text-zinc-400">{item.id}</td>
                      <td className="py-2.5 px-3 max-w-sm">
                        <p className="font-semibold text-zinc-900 dark:text-zinc-100">
                          {item.question}
                        </p>
                        <p className="text-[11px] text-zinc-500 line-clamp-1">
                          {item.answer_preview}
                        </p>
                      </td>
                      <td className="py-2.5 px-3">
                        <span className="font-semibold text-teal-700 dark:text-teal-400 block">
                          {item.target_drug}
                        </span>
                        <span className="font-mono text-[10px] text-zinc-400">
                          {item.expected_section}
                        </span>
                      </td>
                      <td className="py-2.5 px-3 text-end font-mono">
                        {Math.round(item.recall_at_k * 100)}%
                      </td>
                      <td className="py-2.5 px-3 text-end font-mono">
                        {item.reciprocal_rank.toFixed(2)}
                      </td>
                      <td className="py-2.5 px-3 text-end font-mono text-emerald-600 font-semibold">
                        {Math.round(item.faithfulness * 100)}%
                      </td>
                      <td className="py-2.5 px-3 text-end font-mono">
                        {Math.round((item.answer_relevance ?? 1) * 100)}%
                      </td>
                      <td className="py-2.5 px-3 text-center">
                        {item.citation_correct ? (
                          <CheckCircle2 className="w-4 h-4 text-emerald-600 mx-auto" />
                        ) : (
                          <XCircle className="w-4 h-4 text-amber-500 mx-auto" />
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </section>
    </div>
  );
};
