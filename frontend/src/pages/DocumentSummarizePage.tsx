import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { FileSearch, Loader2, Sparkles } from 'lucide-react';
import { apiClient } from '../api/client';
import { CitationList } from '../components/CitationList';
import { MarkdownRenderer } from '../components/MarkdownRenderer';
import { useApp } from '../context/AppContext';
import type { DocumentBrief, DocumentSummaryResponse } from '../types';

export const DocumentSummarizePage: React.FC = () => {
  const { user, language, t } = useApp();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();

  const [documents, setDocuments] = useState<DocumentBrief[]>([]);
  const [selectedDocId, setSelectedDocId] = useState<string>(searchParams.get('doc') || '');
  const [summary, setSummary] = useState<DocumentSummaryResponse | null>(null);
  const [loadingDocs, setLoadingDocs] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiClient
      .listDocuments()
      .then((docs) => {
        setDocuments(docs);
        if (!selectedDocId && docs.length > 0) {
          setSelectedDocId(docs[0].id);
        }
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Could not load documents'))
      .finally(() => setLoadingDocs(false));
  }, []);

  const handleSummarize = async () => {
    if (!user) {
      navigate('/auth');
      return;
    }
    if (!selectedDocId) return;
    setError(null);
    setGenerating(true);
    try {
      const res = await apiClient.summarizeDocument(selectedDocId, language);
      setSummary(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to summarize document');
    } finally {
      setGenerating(false);
    }
  };

  return (
    <div className="space-y-6 animate-fade-in">
      <div className="rounded-3xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-6 shadow-sm space-y-4">
        <div>
          <h1 className="text-2xl font-extrabold text-slate-900 dark:text-white flex items-center gap-2.5">
            <FileSearch className="w-6 h-6 text-sky-600 dark:text-teal-400" />
            {t(
              'Pharmaceutical Document Summarization & Structured Extraction',
              'Synthèse Documentaire & Extraction Structurée',
              'تلخيص النشرات الدوائية واستخراج البيانات المنظمة'
            )}
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            {t(
              'Select an official medication leaflet to synthesize a grounded clinical executive overview and structured JSON entity extraction.',
              'Sélectionnez une notice indexée pour générer une synthèse clinique vérifiée et extraire les entités pharmaceutiques.',
              'اختر وثيقة دوائية مفهرسة لإنشاء ملخص سريري موثق واستخراج البيانات المنظمة.'
            )}
          </p>
        </div>

        {!user && (
          <div className="rounded-xl bg-amber-50 dark:bg-amber-950/50 border border-amber-200 dark:border-amber-800 p-3 text-xs text-amber-800 dark:text-amber-200">
            {t('Sign in required to run AI document summarization.', 'Connexion requise.', 'تسجيل الدخول مطلوب.')}{' '}
            <Link to="/auth" className="font-bold underline">
              {t('Sign In', 'Se connecter', 'تسجيل الدخول')}
            </Link>
          </div>
        )}

        <div className="flex flex-col sm:flex-row gap-3">
          <select
            value={selectedDocId}
            onChange={(e) => setSelectedDocId(e.target.value)}
            disabled={loadingDocs}
            className="flex-1 px-4 py-3 rounded-2xl border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-xs font-semibold"
          >
            {documents.map((doc) => (
              <option key={doc.id} value={doc.id}>
                [{doc.source_authority}] {doc.title} ({doc.version} — {doc.publication_date})
              </option>
            ))}
          </select>

          <button
            type="button"
            disabled={generating || !selectedDocId}
            onClick={handleSummarize}
            className="px-6 py-3 rounded-2xl bg-gradient-to-r from-sky-600 to-teal-500 hover:from-sky-700 hover:to-teal-600 text-white font-bold text-xs flex items-center justify-center gap-2 disabled:opacity-50 transition shadow-sm"
          >
            {generating ? <Loader2 className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4" />}
            {t('Generate Grounded Summary', 'Générer la Synthèse', 'توليد الملخص الموثق')}
          </button>
        </div>

        {error && (
          <div className="rounded-xl bg-rose-50 dark:bg-rose-950/50 border border-rose-200 p-3 text-xs text-rose-700">
            {error}
          </div>
        )}
      </div>

      {summary && (
        <div className="space-y-6">
          {/* Executive Summary Card */}
          <div className="rounded-3xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-6 shadow-sm space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-slate-100 dark:border-slate-800">
              <div className="flex items-center gap-2">
                <span className="px-2.5 py-1 rounded-lg bg-sky-100 text-sky-800 dark:bg-sky-900/50 dark:text-sky-300 text-xs font-bold">
                  {summary.source_authority}
                </span>
                <span className="text-xs text-slate-500">
                  Version {summary.version} • Published {summary.publication_date}
                </span>
              </div>
            </div>

            <MarkdownRenderer content={summary.executive_summary} />

            {/* Structured Entity Grid */}
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 pt-3">
              <div className="rounded-xl bg-slate-50 dark:bg-slate-950 p-3.5 border border-slate-200 dark:border-slate-800">
                <span className="text-[11px] text-slate-500 block">Brand Name</span>
                <strong className="text-xs">{summary.structured_extraction.brand_name || 'N/A'}</strong>
              </div>
              <div className="rounded-xl bg-slate-50 dark:bg-slate-950 p-3.5 border border-slate-200 dark:border-slate-800">
                <span className="text-[11px] text-slate-500 block">Generic Name (INN)</span>
                <strong className="text-xs">{summary.structured_extraction.generic_name || 'N/A'}</strong>
              </div>
              <div className="rounded-xl bg-slate-50 dark:bg-slate-950 p-3.5 border border-slate-200 dark:border-slate-800">
                <span className="text-[11px] text-slate-500 block">Active Ingredients</span>
                <strong className="text-xs">
                  {summary.structured_extraction.active_ingredients.join(', ') || 'N/A'}
                </strong>
              </div>
              <div className="rounded-xl bg-slate-50 dark:bg-slate-950 p-3.5 border border-slate-200 dark:border-slate-800">
                <span className="text-[11px] text-slate-500 block">Attested Dosages</span>
                <strong className="text-xs">
                  {summary.structured_extraction.dosages.join(', ') || 'See posology'}
                </strong>
              </div>
            </div>

            <CitationList citations={summary.citations} />
          </div>

          {/* Extracted Clinical Sections */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {Object.entries(summary.key_sections).map(([secTitle, secBody]) => (
              <div
                key={secTitle}
                className="rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-5 space-y-2"
              >
                <h3 className="text-sm font-bold text-sky-700 dark:text-teal-300">{secTitle}</h3>
                <p className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed whitespace-pre-line">
                  {secBody}
                </p>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
