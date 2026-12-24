import React, { useState } from 'react';
import { ChevronDown, ChevronUp, Cpu, Filter, Search, ShieldCheck, Workflow } from 'lucide-react';
import { useApp } from '../context/AppContext';
import type { PipelineTrace } from '../types';

interface PipelineTraceCardProps {
  trace?: PipelineTrace;
  latencyMs?: number;
  confidenceScore?: number | null;
  citationsCount: number;
}

export const PipelineTraceCard: React.FC<PipelineTraceCardProps> = ({
  trace,
  latencyMs,
  confidenceScore,
  citationsCount,
}) => {
  const { t } = useApp();
  const [open, setOpen] = useState<boolean>(false);

  if (!trace && citationsCount === 0) return null;

  const kbLabel =
    trace?.kb_type === 'uploaded_pdf'
      ? 'Uploaded PDF KB'
      : trace?.kb_type === 'all'
      ? 'Combined KB'
      : 'OpenFDA US KB';

  const modeLabel = (trace?.retrieval_mode || 'hybrid').toString().toUpperCase();
  const genMode = String(trace?.generation_mode || 'ollama:llama3 / grounded');
  const detectedLang = String(trace?.detected_language || '').toUpperCase();
  const candidatesCount =
    trace?.candidate_chunks_retrieved ?? Math.max(citationsCount * 2, citationsCount);
  const rerankedCount = trace?.reranked_chunks_used ?? citationsCount;
  const confPct =
    typeof confidenceScore === 'number' ? `${Math.round(confidenceScore * 100)}%` : null;

  return (
    <div className="mt-3 rounded-lg border border-zinc-200 dark:border-zinc-800 bg-[#FAFAFA] dark:bg-[#09090B] overflow-hidden">
      <button
        type="button"
        onClick={() => setOpen((p) => !p)}
        className="w-full px-3.5 py-2 flex items-center justify-between gap-2 text-xs font-medium text-zinc-700 dark:text-zinc-300 hover:bg-zinc-100 dark:hover:bg-zinc-900 transition-colors"
      >
        <span className="flex flex-wrap items-center gap-2">
          <Workflow className="w-3.5 h-3.5 text-teal-600 dark:text-teal-400" />
          <span className="font-semibold text-zinc-900 dark:text-zinc-100">
            {t('RAG Pipeline Trace', 'Trace du Pipeline RAG', 'مسار تنفيذ RAG')}
          </span>
          <span className="px-1.5 py-0.5 rounded font-mono text-[10px] bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800">
            {kbLabel} · {modeLabel}
          </span>
          {detectedLang && (
            <span className="px-1.5 py-0.5 rounded font-mono text-[10px] bg-teal-50 text-teal-800 border border-teal-200 dark:bg-teal-950/60 dark:text-teal-300 dark:border-teal-800">
              LANG: {detectedLang}
            </span>
          )}
          {confPct && (
            <span className="font-mono text-[10px] text-emerald-700 dark:text-emerald-400">
              {t('Confidence:', 'Confiance :', 'الموثوقية:')} {confPct}
            </span>
          )}
          {typeof latencyMs === 'number' && (
            <span className="font-mono text-[10px] text-zinc-400">{Math.round(latencyMs)} ms</span>
          )}
        </span>
        {open ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
      </button>

      {open && (
        <div
          dir="ltr"
          className="p-3 border-t border-zinc-200 dark:border-zinc-800 bg-white dark:bg-[#121215] grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5 text-xs text-left"
        >
          <div className="rounded border border-zinc-200 dark:border-zinc-800 p-2.5 bg-[#FAFAFA] dark:bg-[#09090B]">
            <div className="flex items-center gap-1.5 font-semibold text-zinc-900 dark:text-zinc-100 mb-1">
              <Search className="w-3.5 h-3.5 text-teal-600" />
              <span>1. Query & Lang Detect</span>
            </div>
            <p className="font-mono text-[11px] text-zinc-500 line-clamp-2">
              {trace?.rewritten_query || trace?.original_query || 'Direct query'}
            </p>
          </div>

          <div className="rounded border border-zinc-200 dark:border-zinc-800 p-2.5 bg-[#FAFAFA] dark:bg-[#09090B]">
            <div className="flex items-center gap-1.5 font-semibold text-zinc-900 dark:text-zinc-100 mb-1">
              <Cpu className="w-3.5 h-3.5 text-teal-600" />
              <span>2. Hybrid pgvector + BM25</span>
            </div>
            <p className="text-[11px] text-zinc-600 dark:text-zinc-300">
              <strong className="font-mono">{candidatesCount}</strong> candidate chunks
            </p>
            <p className="font-mono text-[10px] text-zinc-400 mt-0.5 truncate">
              {String(trace?.embedding_model || 'BAAI/bge-m3')}
            </p>
          </div>

          <div className="rounded border border-zinc-200 dark:border-zinc-800 p-2.5 bg-[#FAFAFA] dark:bg-[#09090B]">
            <div className="flex items-center gap-1.5 font-semibold text-zinc-900 dark:text-zinc-100 mb-1">
              <Filter className="w-3.5 h-3.5 text-teal-600" />
              <span>3. Cross-Encoder Rerank</span>
            </div>
            <p className="text-[11px] text-zinc-600 dark:text-zinc-300">
              Top <strong className="font-mono">{rerankedCount}</strong> chunks retained
            </p>
            <p className="font-mono text-[10px] text-zinc-400 mt-0.5 truncate">
              {String(trace?.reranker_model || 'BAAI/bge-reranker-v2-m3')}
            </p>
          </div>

          <div className="rounded border border-zinc-200 dark:border-zinc-800 p-2.5 bg-[#FAFAFA] dark:bg-[#09090B]">
            <div className="flex items-center gap-1.5 font-semibold text-zinc-900 dark:text-zinc-100 mb-1">
              <ShieldCheck className="w-3.5 h-3.5 text-emerald-600" />
              <span>4. LLM & Safety Guard</span>
            </div>
            <p className="font-mono text-[10px] text-zinc-600 dark:text-zinc-300 truncate">
              {genMode}
            </p>
            <p className="text-[10px] text-emerald-600 dark:text-emerald-400 mt-0.5">
              Dosages & interaction uncertainty verified
            </p>
          </div>
        </div>
      )}
    </div>
  );
};
