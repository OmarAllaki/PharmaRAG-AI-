import React, { useState } from 'react';
import { BookOpen, ChevronDown, ChevronUp, ExternalLink, FileText, Globe } from 'lucide-react';
import type { SourceCitation } from '../types';
import { useApp } from '../context/AppContext';

interface CitationDrawerProps {
  citations: SourceCitation[];
  responseLanguage?: string | null;
}

export const CitationDrawer: React.FC<CitationDrawerProps> = ({
  citations,
  responseLanguage,
}) => {
  const { t } = useApp();
  const [expanded, setExpanded] = useState<boolean>(true);

  if (!citations || citations.length === 0) return null;

  return (
    <div className="mt-3 rounded-lg border border-zinc-200 dark:border-zinc-800 bg-[#FAFAFA] dark:bg-[#09090B] overflow-hidden">
      <button
        type="button"
        onClick={() => setExpanded((p) => !p)}
        className="w-full px-3.5 py-2.5 flex items-center justify-between text-xs font-semibold text-zinc-800 dark:text-zinc-100 hover:bg-zinc-100 dark:hover:bg-zinc-900 transition-colors"
      >
        <span className="flex flex-wrap items-center gap-2">
          <BookOpen className="w-3.5 h-3.5 text-teal-600 dark:text-teal-400" />
          <span>
            {t(
              `Retrieved Source Documents (${citations.length})`,
              `Documents Sources Retrouvés (${citations.length})`,
              `المصادر المسترجعة (${citations.length})`
            )}
          </span>
        </span>
        <span className="inline-flex items-center gap-1 text-zinc-500 dark:text-zinc-400 font-mono text-[11px]">
          {expanded
            ? t('Hide', 'Masquer', 'إخفاء')
            : t('Show sources', 'Afficher', 'عرض')}
          {expanded ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
        </span>
      </button>

      {expanded && (
        <div className="p-3 space-y-2.5 border-t border-zinc-200 dark:border-zinc-800 bg-white dark:bg-[#121215]">
          {citations.map((cit, idx) => {
            const bestScore = Math.max(cit.rerank_score || 0, cit.semantic_score || 0);
            const pct = Math.min(99, Math.max(12, Math.round(bestScore * 100)));
            const origLang = (cit.original_language || 'en').toUpperCase();
            const isPdfSource =
              cit.source_authority === 'LEAFLET' ||
              cit.source_authority === 'USER_PDF' ||
              cit.source_authority === 'UPLOADED_PDF';
            const showTranslationNotice =
              responseLanguage &&
              responseLanguage.toLowerCase() !== origLang.toLowerCase();

            return (
              <div
                key={`${cit.chunk_id}-${idx}`}
                dir="ltr"
                className="rounded-md border border-zinc-200 dark:border-zinc-800 p-3 bg-[#FAFAFA] dark:bg-[#09090B] text-left"
              >
                <div className="flex flex-wrap items-center justify-between gap-2 mb-1.5">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="px-2 py-0.5 rounded font-mono text-[10px] font-semibold bg-zinc-900 text-white dark:bg-teal-600">
                      Source {idx + 1}
                    </span>

                    <span className="text-xs font-semibold text-zinc-900 dark:text-zinc-100 inline-flex items-center gap-1">
                      <FileText className="w-3.5 h-3.5 text-teal-600 dark:text-teal-400" />
                      {cit.document_title}
                    </span>

                    {/* Exact Source Section */}
                    <span className="px-2 py-0.5 rounded font-mono text-[10px] font-medium bg-teal-50 text-teal-800 border border-teal-200 dark:bg-teal-950/60 dark:text-teal-300 dark:border-teal-800">
                      {cit.section_title}
                    </span>

                    {/* PDF Page Number Badge */}
                    {(isPdfSource || cit.page_number > 0) && (
                      <span className="px-2 py-0.5 rounded font-mono text-[10px] font-semibold bg-amber-50 text-amber-800 border border-amber-200 dark:bg-amber-950/60 dark:text-amber-300 dark:border-amber-800">
                        Page {cit.page_number || 1}
                      </span>
                    )}

                    {/* Original Document Language Badge */}
                    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded font-mono text-[10px] bg-zinc-100 text-zinc-600 border border-zinc-200 dark:bg-zinc-800 dark:text-zinc-300 dark:border-zinc-700">
                      <Globe className="w-2.5 h-2.5" />
                      Original: {origLang} ({cit.source_authority})
                    </span>
                  </div>

                  <div className="flex items-center gap-2 font-mono text-[11px]">
                    {cit.source_url && cit.source_url.startsWith('http') && (
                      <a
                        href={cit.source_url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 text-teal-600 dark:text-teal-400 hover:underline"
                      >
                        <span>DailyMed / FDA</span>
                        <ExternalLink className="w-3 h-3" />
                      </a>
                    )}
                    <span className="px-1.5 py-0.5 rounded bg-emerald-50 text-emerald-700 border border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800 font-semibold">
                      {pct}%
                    </span>
                  </div>
                </div>

                {showTranslationNotice && (
                  <p className="text-[11px] text-zinc-500 dark:text-zinc-400 mb-1.5 italic">
                    {t(
                      `Note: Answer synthesized in ${responseLanguage.toUpperCase()} from verbatim ${origLang} regulatory source text below.`,
                      `Note : Réponse formulée en ${responseLanguage.toUpperCase()} à partir du texte source original (${origLang}) ci-dessous.`,
                      `ملاحظة: تمت صياغة الإجابة من النص التنظيمي الأصلي (${origLang}) أدناه.`
                    )}
                  </p>
                )}

                <p className="text-xs text-zinc-600 dark:text-zinc-300 leading-relaxed ps-3 border-s-2 border-teal-600 dark:border-teal-400 my-1">
                  “{cit.excerpt}”
                </p>

                <div className="mt-1.5 flex flex-wrap gap-3 font-mono text-[10px] text-zinc-400 tabular-nums">
                  <span>Rerank: {Math.round((cit.rerank_score || 0) * 100)}%</span>
                  <span>Vector (BGE-M3): {Math.round((cit.semantic_score || 0) * 100)}%</span>
                  <span>BM25: {Math.round((cit.bm25_score || 0) * 100)}%</span>
                  <span>Ref: {cit.version}</span>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};
