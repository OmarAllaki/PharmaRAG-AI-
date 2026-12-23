import React, { useState } from 'react';
import { BookOpenCheck, ChevronDown, ChevronUp, FileCheck2 } from 'lucide-react';
import type { SourceCitation } from '../types';
import { useApp } from '../context/AppContext';

interface CitationListProps {
  citations: SourceCitation[];
}

export const CitationList: React.FC<CitationListProps> = ({ citations }) => {
  const { t } = useApp();
  const [expanded, setExpanded] = useState<boolean>(true);

  if (!citations || citations.length === 0) return null;

  return (
    <div className="mt-3 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/80 dark:bg-slate-900/70 overflow-hidden">
      <button
        type="button"
        onClick={() => setExpanded((p) => !p)}
        className="w-full px-3.5 py-2.5 flex items-center justify-between text-xs font-semibold text-slate-700 dark:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800/70 transition"
      >
        <span className="flex items-center gap-2">
          <BookOpenCheck className="w-4 h-4 text-teal-600 dark:text-teal-400" />
          {t(
            `Verified Pharmaceutical Sources (${citations.length})`,
            `Sources Pharmaceutiques Vérifiées (${citations.length})`,
            `المصادر الدوائية الموثقة (${citations.length})`
          )}
        </span>
        {expanded ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
      </button>

      {expanded && (
        <div className="p-3 pt-1 space-y-2.5 border-t border-slate-200/70 dark:border-slate-800">
          {citations.map((cit, idx) => (
            <div
              key={`${cit.chunk_id}-${idx}`}
              className="rounded-lg bg-white dark:bg-slate-950 p-3 border border-slate-200/80 dark:border-slate-800 shadow-sm"
            >
              <div className="flex flex-wrap items-center justify-between gap-2 mb-1.5">
                <div className="flex items-center gap-2">
                  <span className="px-2 py-0.5 rounded-full text-[11px] font-bold bg-teal-100 text-teal-800 dark:bg-teal-900/60 dark:text-teal-200">
                    Source {idx + 1}
                  </span>
                  <span className="px-2 py-0.5 rounded text-[11px] font-semibold bg-sky-100 text-sky-800 dark:bg-sky-900/50 dark:text-sky-300">
                    {cit.source_authority}
                  </span>
                  <span className="text-xs font-semibold text-slate-800 dark:text-slate-100 flex items-center gap-1">
                    <FileCheck2 className="w-3.5 h-3.5 text-sky-600" />
                    {cit.document_title}
                  </span>
                </div>

                <div className="flex items-center gap-2 text-[11px] text-slate-500 dark:text-slate-400">
                  <span>v: {cit.version}</span>
                  <span>•</span>
                  <span>{cit.publication_date}</span>
                  <span>•</span>
                  <span>
                    p.{cit.page_number} ({cit.section_title})
                  </span>
                </div>
              </div>

              <p className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed bg-slate-50 dark:bg-slate-900/80 p-2.5 rounded border-s-2 border-teal-500">
                “{cit.excerpt}”
              </p>

              <div className="mt-2 flex flex-wrap gap-3 text-[11px] text-slate-500 dark:text-slate-400">
                <span>
                  Rerank Relevance:{' '}
                  <strong className="text-teal-600 dark:text-teal-400">
                    {Math.round((cit.rerank_score || 0) * 100)}%
                  </strong>
                </span>
                <span>Vector: {Math.round((cit.semantic_score || 0) * 100)}%</span>
                <span>BM25: {Math.round((cit.bm25_score || 0) * 100)}%</span>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
