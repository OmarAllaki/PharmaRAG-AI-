import React, { useEffect, useState } from 'react';
import {
  BookOpen,
  CheckCircle2,
  FileSearch,
  FileText,
  FileUp,
  Loader2,
  MessageSquare,
  Send,
  ShieldCheck,
  Trash2,
  Upload,
} from 'lucide-react';
import { CitationDrawer } from '../components/CitationDrawer';
import { MarkdownRenderer } from '../components/MarkdownRenderer';
import { useApp } from '../context/AppContext';
import { apiClient } from '../services/api';
import type {
  ChatAskResponse,
  DocumentBrief,
  DocumentDetail,
  DocumentSummaryResponse,
} from '../types';
import { formatActiveIngredients } from '../utils/clinicalDomains';

export const PdfAnalysisPage: React.FC = () => {
  const { user, defaultRetrievalMode, activateDemoSession, language, t } = useApp();

  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState('');
  const [uploading, setUploading] = useState(false);
  const [uploadedResult, setUploadedResult] = useState<DocumentDetail | null>(null);

  const [pdfDocuments, setPdfDocuments] = useState<DocumentBrief[]>([]);
  const [selectedPdfId, setSelectedPdfId] = useState<string>('');
  const [loadingDocs, setLoadingDocs] = useState(true);

  const [summarizingId, setSummarizingId] = useState<string | null>(null);
  const [activeSummary, setActiveSummary] = useState<DocumentSummaryResponse | null>(null);

  // Integrated "Query This PDF" state calling POST /api/documents/{id}/query
  const [pdfQuestion, setPdfQuestion] = useState<string>('');
  const [queryingPdf, setQueryingPdf] = useState<boolean>(false);
  const [pdfAnswer, setPdfAnswer] = useState<ChatAskResponse | null>(null);

  const [error, setError] = useState<string | null>(null);

  const loadPdfDocuments = (preferId?: string) => {
    setLoadingDocs(true);
    apiClient
      .listDocuments({ kb_type: 'uploaded_pdf' })
      .then((docs) => {
        const filtered = docs.filter(
          (d) =>
            d.kb_type === 'uploaded_pdf' ||
            d.source_authority === 'LEAFLET' ||
            d.source_authority === 'USER_PDF'
        );
        setPdfDocuments(filtered);
        if (preferId) {
          setSelectedPdfId(preferId);
        } else if (!selectedPdfId && filtered.length > 0) {
          setSelectedPdfId(filtered[0].id);
        }
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Could not load PDF documents'))
      .finally(() => setLoadingDocs(false));
  };

  useEffect(() => {
    loadPdfDocuments();
  }, []);

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) {
      setError(
        t(
          'Please select a PDF (or DOCX / TXT) leaflet to upload.',
          'Veuillez sélectionner une notice PDF (ou DOCX / TXT).',
          'يرجى اختيار ملف PDF.'
        )
      );
      return;
    }

    setError(null);
    setUploading(true);
    setUploadedResult(null);

    try {
      if (!user) {
        await activateDemoSession('admin');
      }
      const today = new Date().toISOString().slice(0, 10);
      const formData = new FormData();
      formData.append('file', file);
      if (title.trim()) formData.append('title', title.trim());
      formData.append('source_authority', 'LEAFLET');
      formData.append('publication_date', today);
      formData.append('version', 'USER-PDF-1.0');
      formData.append('language', language);

      const created = await apiClient.uploadDocument(formData);
      setUploadedResult(created);
      setSelectedPdfId(created.id);
      setPdfAnswer(null);
      setActiveSummary(null);
      setFile(null);
      setTitle('');
      loadPdfDocuments(created.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'PDF upload failed');
    } finally {
      setUploading(false);
    }
  };

  const handleSummarize = async (docId: string) => {
    if (!docId) return;
    setError(null);
    setSummarizingId(docId);
    try {
      if (!user) {
        await activateDemoSession('admin');
      }
      const res = await apiClient.summarizeDocument(docId, language);
      setActiveSummary(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to summarize PDF');
    } finally {
      setSummarizingId(null);
    }
  };

  const handleQueryThisPdf = async (customQuestion?: string) => {
    const targetId = selectedPdfId || uploadedResult?.id;
    const q = (customQuestion ?? pdfQuestion).trim();
    if (!targetId || !q || queryingPdf) return;

    setError(null);
    setQueryingPdf(true);
    try {
      if (!user) {
        await activateDemoSession('admin');
      }
      const res = await apiClient.queryDocument(targetId, {
        question: q,
        retrieval_mode: defaultRetrievalMode,
      });
      setPdfAnswer(res);
      if (!customQuestion) setPdfQuestion('');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'PDF query failed');
    } finally {
      setQueryingPdf(false);
    }
  };

  const handleDelete = async (id: string) => {
    try {
      await apiClient.deleteDocument(id);
      setPdfDocuments((prev) => {
        const next = prev.filter((d) => d.id !== id);
        if (selectedPdfId === id) {
          setSelectedPdfId(next[0]?.id || '');
        }
        return next;
      });
      if (activeSummary?.document_id === id) setActiveSummary(null);
      if (uploadedResult?.id === id) setUploadedResult(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Delete failed');
    }
  };

  const selectedDoc = pdfDocuments.find((d) => d.id === selectedPdfId);

  const citedPages = Array.from(
    new Set((pdfAnswer?.citations || []).map((c) => c.page_number || 1))
  ).sort((a, b) => a - b);

  return (
    <div className="space-y-6">
      {/* Top Grid: Upload Leaflet + Integrated "Query This PDF" Panel */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        {/* Left: Upload Pharmaceutical PDF Leaflet */}
        <section className="lg:col-span-5 rounded-lg bg-white dark:bg-[#121215] border border-zinc-200 dark:border-zinc-800 p-5 space-y-4">
          <div>
            <div className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded bg-teal-50 text-teal-800 border border-teal-200 dark:bg-teal-950/60 dark:text-teal-300 dark:border-teal-800 font-mono text-[10px] font-semibold mb-2">
              <ShieldCheck className="w-3 h-3" />
              <span>
                {t(
                  'User / Session Isolated PDF KB',
                  'Base PDF Isolée par Utilisateur / Session',
                  'قاعدة PDF معزولة لكل مستخدم'
                )}
              </span>
            </div>
            <h1 className="text-xl font-bold text-zinc-900 dark:text-zinc-100">
              {t(
                'PDF Document Analysis',
                'Analyse de Notices PDF',
                'تحليل الوثائق الدوائية PDF'
              )}
            </h1>
            <p className="text-xs text-zinc-500 mt-1 leading-relaxed">
              {t(
                'Upload pharmaceutical PDF leaflets to extract page-level chunks, summarize key warnings, and run page-cited RAG queries.',
                'Importez vos notices PDF pour extraire le texte page par page, résumer le document et poser des questions avec citations de pages.',
                'ارفع نشرات PDF لاستخراج النصوص بأرقام الصفحات وتلخيصها وطرح أسئلة عليها.'
              )}
            </p>
          </div>

          {error && (
            <div className="rounded-md bg-red-50 border border-red-200 p-3 text-xs text-red-700">
              {error}
            </div>
          )}

          {uploadedResult && (
            <div className="rounded-md bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 p-3 text-xs text-emerald-900 dark:text-emerald-200 flex items-start gap-2">
              <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0 mt-0.5" />
              <div>
                <p className="font-semibold">{uploadedResult.title}</p>
                <p className="font-mono text-[11px] mt-0.5">
                  {uploadedResult.chunk_count} chunks indexed
                  {uploadedResult.extracted_metadata?.page_count
                    ? ` · ${uploadedResult.extracted_metadata.page_count} pages`
                    : ''}
                </p>
              </div>
            </div>
          )}

          <form onSubmit={handleUpload} className="space-y-3.5">
            <label className="block cursor-pointer rounded-md border border-dashed border-zinc-300 dark:border-zinc-700 hover:border-teal-600 bg-[#FAFAFA] dark:bg-[#09090B] p-5 text-center transition-colors">
              <Upload className="w-6 h-6 mx-auto text-teal-600 mb-1.5" />
              <p className="text-xs font-semibold text-zinc-800 dark:text-zinc-100">
                {file
                  ? file.name
                  : t(
                      'Select PDF Leaflet (.pdf, .docx, .txt)',
                      'Choisir une notice PDF (.pdf, .docx, .txt)',
                      'اختر ملف PDF'
                    )}
              </p>
              <p className="font-mono text-[11px] text-zinc-400 mt-0.5">
                {file ? `${(file.size / 1024).toFixed(1)} KB` : 'Max 20 MB · Page-indexed'}
              </p>
              <input
                type="file"
                accept=".pdf,.docx,.txt"
                onChange={(e) => setFile(e.target.files?.[0] || null)}
                className="hidden"
              />
            </label>

            <div>
              <label className="block text-xs font-semibold text-zinc-700 dark:text-zinc-300 mb-1">
                {t('Leaflet Title (Optional)', 'Titre de la notice (optionnel)', 'عنوان الوثيقة (اختياري)')}
              </label>
              <input
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g., Amoxicillin 500mg Official Package Insert"
                className="w-full px-3 py-2 rounded-md border border-zinc-200 dark:border-zinc-800 bg-[#FAFAFA] dark:bg-[#09090B] text-xs focus:outline-none focus:border-teal-600"
              />
            </div>

            <button
              type="submit"
              disabled={uploading || !file}
              className="w-full py-2.5 rounded-md bg-zinc-900 hover:bg-zinc-800 dark:bg-teal-600 dark:hover:bg-teal-500 text-white font-semibold text-xs flex items-center justify-center gap-2 disabled:opacity-50 transition-colors"
            >
              {uploading ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" />
                  <span>{t('Indexing PDF pages...', 'Indexation des pages PDF...', 'جاري الفهرسة...')}</span>
                </>
              ) : (
                <>
                  <FileUp className="w-4 h-4" />
                  <span>{t('Upload & Index PDF', 'Importer & Indexer le PDF', 'رفع وفهرسة PDF')}</span>
                </>
              )}
            </button>
          </form>
        </section>

        {/* Right: Integrated "Query This PDF" (/api/documents/{id}/query) + Summarize */}
        <section className="lg:col-span-7 rounded-lg bg-white dark:bg-[#121215] border border-zinc-200 dark:border-zinc-800 p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-zinc-100 dark:border-zinc-800">
            <div>
              <span className="font-mono text-[10px] font-semibold uppercase tracking-widest text-teal-600 dark:text-teal-400">
                POST /api/documents/{'{id}'}/query
              </span>
              <h2 className="text-base font-bold text-zinc-900 dark:text-zinc-100">
                {t(
                  'Query & Summarize Uploaded PDF (With Source Page Numbers)',
                  'Interroger & Résumer le PDF (Avec Numéros de Pages)',
                  'استفسار وتلخيص ملف PDF (مع أرقام الصفحات)'
                )}
              </h2>
            </div>

            {selectedPdfId && (
              <button
                type="button"
                onClick={() => handleSummarize(selectedPdfId)}
                disabled={summarizingId === selectedPdfId}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md border border-zinc-200 dark:border-zinc-800 hover:border-teal-600 text-xs font-semibold transition-colors"
              >
                {summarizingId === selectedPdfId ? (
                  <Loader2 className="w-3.5 h-3.5 animate-spin" />
                ) : (
                  <FileSearch className="w-3.5 h-3.5 text-teal-600" />
                )}
                <span>{t('Summarize Leaflet', 'Résumer la Notice', 'تلخيص النشرة')}</span>
              </button>
            )}
          </div>

          {pdfDocuments.length === 0 ? (
            <div className="rounded-md bg-[#FAFAFA] dark:bg-[#09090B] border border-dashed border-zinc-200 dark:border-zinc-800 p-8 text-center text-xs text-zinc-500">
              {t(
                'Upload a pharmaceutical PDF on the left to enable scoped page-level Q&A and summarization.',
                'Importez une notice PDF à gauche pour activer le résumé automatique et les questions par page.',
                'قم برفع ملف PDF على اليسار لتفعيل التلخيص والأسئلة الموثقة بأرقام الصفحات.'
              )}
            </div>
          ) : (
            <div className="space-y-4">
              {/* Target PDF Selector */}
              <div>
                <label className="block text-xs font-semibold text-zinc-600 dark:text-zinc-400 mb-1">
                  {t('Selected PDF Document', 'Document PDF sélectionné', 'ملف PDF المحدد')}
                </label>
                <select
                  value={selectedPdfId}
                  onChange={(e) => {
                    setSelectedPdfId(e.target.value);
                    setPdfAnswer(null);
                    setActiveSummary(null);
                  }}
                  className="w-full px-3 py-2 rounded-md border border-zinc-200 dark:border-zinc-800 bg-[#FAFAFA] dark:bg-[#09090B] text-xs font-medium"
                >
                  {pdfDocuments.map((doc) => (
                    <option key={doc.id} value={doc.id}>
                      {doc.title} ({doc.chunk_count} chunks)
                    </option>
                  ))}
                </select>
              </div>

              {/* Quick Scoped PDF Questions */}
              <div className="flex flex-wrap gap-1.5">
                {[
                  t(
                    'What are the main indications and dosage instructions?',
                    'Quelles sont les indications et instructions de posologie ?',
                    'ما هي دواعي الاستعمال وتعليمات الجرعة؟'
                  ),
                  t(
                    'What contraindications and warnings appear in this leaflet?',
                    'Quelles contre-indications et mises en garde figurent dans cette notice ?',
                    'ما هي موانع الاستعمال والتحذيرات الواردة في هذه النشرة؟'
                  ),
                ].map((q, idx) => (
                  <button
                    key={idx}
                    type="button"
                    disabled={queryingPdf}
                    onClick={() => handleQueryThisPdf(q)}
                    className="px-2.5 py-1 rounded border border-zinc-200 dark:border-zinc-800 bg-[#FAFAFA] dark:bg-[#09090B] hover:border-teal-600 text-xs transition-colors"
                  >
                    {q}
                  </button>
                ))}
              </div>

              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  handleQueryThisPdf();
                }}
                className="flex gap-2"
              >
                <input
                  type="text"
                  value={pdfQuestion}
                  onChange={(e) => setPdfQuestion(e.target.value)}
                  disabled={queryingPdf}
                  placeholder={t(
                    `Ask a question on ${selectedDoc?.title || 'this PDF'}...`,
                    `Poser une question sur ${selectedDoc?.title || 'ce PDF'}...`,
                    'اطرح سؤالاً حول هذا الملف...'
                  )}
                  className="flex-1 px-3.5 py-2 rounded-md border border-zinc-200 dark:border-zinc-800 bg-[#FAFAFA] dark:bg-[#09090B] text-xs sm:text-sm focus:outline-none focus:border-teal-600"
                />
                <button
                  type="submit"
                  disabled={queryingPdf || !pdfQuestion.trim()}
                  className="px-4 py-2 rounded-md bg-teal-600 hover:bg-teal-700 text-white text-xs font-semibold inline-flex items-center gap-1.5 disabled:opacity-50 transition-colors"
                >
                  {queryingPdf ? (
                    <Loader2 className="w-3.5 h-3.5 animate-spin" />
                  ) : (
                    <Send className="w-3.5 h-3.5" />
                  )}
                  <span>{t('Query PDF', 'Interroger PDF', 'بحث في PDF')}</span>
                </button>
              </form>

              {/* Scoped PDF Query Answer with Highlighted PDF Source Pages */}
              {pdfAnswer && (
                <div className="rounded-md bg-[#FAFAFA] dark:bg-[#09090B] border border-zinc-200 dark:border-zinc-800 p-4 space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2 pb-2 border-b border-zinc-200 dark:border-zinc-800 text-xs">
                    <span className="font-semibold text-zinc-900 dark:text-zinc-100 flex items-center gap-1.5">
                      <MessageSquare className="w-3.5 h-3.5 text-teal-600" />
                      {pdfAnswer.question}
                    </span>

                    {citedPages.length > 0 && (
                      <div className="flex items-center gap-1" dir="ltr">
                        <BookOpen className="w-3.5 h-3.5 text-amber-600" />
                        {citedPages.map((p) => (
                          <span
                            key={p}
                            className="px-2 py-0.5 rounded font-mono text-[10px] font-semibold bg-amber-50 text-amber-800 border border-amber-200 dark:bg-amber-950/60 dark:text-amber-300 dark:border-amber-800"
                          >
                            Page {p}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>

                  <MarkdownRenderer content={pdfAnswer.answer} />
                  <CitationDrawer
                    citations={pdfAnswer.citations}
                    responseLanguage={pdfAnswer.detected_language || pdfAnswer.language}
                  />
                </div>
              )}
            </div>
          )}
        </section>
      </div>

      {/* PDF Summary Output */}
      {activeSummary && (
        <section className="rounded-lg bg-white dark:bg-[#121215] border border-zinc-200 dark:border-zinc-800 p-6 space-y-4">
          <div className="pb-3 border-b border-zinc-100 dark:border-zinc-800">
            <span className="font-mono text-[10px] uppercase font-semibold text-teal-600">
              {t('STRUCTURED LEAFLET SUMMARY', 'SYNTHÈSE STRUCTURÉE DU PDF', 'ملخص النشرة الدوائية')}
            </span>
            <h2 className="text-lg font-bold text-zinc-900 dark:text-zinc-100">
              {activeSummary.document_title}
            </h2>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
            <div className="rounded-md bg-[#FAFAFA] dark:bg-[#09090B] p-3 border border-zinc-200 dark:border-zinc-800">
              <span className="text-zinc-400 block">{t('Detected Medicine', 'Médicament détecté', 'الدواء')}</span>
              <strong>{activeSummary.structured_extraction.brand_name || '—'}</strong>
            </div>
            <div className="rounded-md bg-[#FAFAFA] dark:bg-[#09090B] p-3 border border-zinc-200 dark:border-zinc-800">
              <span className="text-zinc-400 block">{t('Active Substances', 'Principes actifs', 'المواد الفعالة')}</span>
              <strong>
                {formatActiveIngredients(activeSummary.structured_extraction.active_ingredients) || '—'}
              </strong>
            </div>
            <div className="rounded-md bg-[#FAFAFA] dark:bg-[#09090B] p-3 border border-zinc-200 dark:border-zinc-800">
              <span className="text-zinc-400 block">{t('Detected Dosages', 'Dosages relevés', 'الجرعات')}</span>
              <strong className="font-mono">
                {activeSummary.structured_extraction.dosages.join(', ') || '—'}
              </strong>
            </div>
          </div>

          <MarkdownRenderer content={activeSummary.executive_summary} />
          <CitationDrawer citations={activeSummary.citations} />
        </section>
      )}

      {/* List of Uploaded PDFs */}
      <section className="rounded-lg bg-white dark:bg-[#121215] border border-zinc-200 dark:border-zinc-800 p-5 space-y-3">
        <h2 className="text-sm font-bold text-zinc-900 dark:text-zinc-100 flex items-center gap-2">
          <FileText className="w-4 h-4 text-teal-600" />
          <span>
            {t(
              `Uploaded PDF Documents (${pdfDocuments.length})`,
              `Notices PDF Importées (${pdfDocuments.length})`,
              `ملفات PDF المرفوعة (${pdfDocuments.length})`
            )}
          </span>
        </h2>

        {loadingDocs ? (
          <div className="py-6 flex items-center justify-center gap-2 text-xs text-zinc-500">
            <Loader2 className="w-4 h-4 animate-spin text-teal-600" />
            <span>{t('Loading...', 'Chargement...', 'جاري التحميل...')}</span>
          </div>
        ) : pdfDocuments.length === 0 ? (
          <p className="text-xs text-zinc-500">
            {t('No uploaded PDFs in your session yet.', 'Aucun PDF importé dans cette session.', 'لا توجد ملفات PDF مرفوعة بعد.')}
          </p>
        ) : (
          <div className="divide-y divide-zinc-100 dark:divide-zinc-800">
            {pdfDocuments.map((doc) => (
              <div
                key={doc.id}
                className="py-3 flex flex-wrap items-center justify-between gap-3 text-xs"
              >
                <div>
                  <p className="font-semibold text-zinc-900 dark:text-zinc-100">{doc.title}</p>
                  <p className="font-mono text-[11px] text-zinc-400">
                    {doc.filename} · {doc.chunk_count} chunks
                  </p>
                </div>

                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setSelectedPdfId(doc.id)}
                    className={`px-2.5 py-1 rounded border font-semibold transition-colors ${
                      selectedPdfId === doc.id
                        ? 'bg-zinc-900 text-white border-zinc-900 dark:bg-teal-600 dark:border-teal-600'
                        : 'border-zinc-200 dark:border-zinc-800 hover:border-teal-600'
                    }`}
                  >
                    {t('Select for Q&A', 'Sélectionner', 'تحديد')}
                  </button>
                  <button
                    type="button"
                    onClick={() => handleSummarize(doc.id)}
                    className="px-2.5 py-1 rounded border border-zinc-200 dark:border-zinc-800 hover:border-teal-600 font-semibold"
                  >
                    {t('Summarize', 'Résumer', 'تلخيص')}
                  </button>
                  <button
                    type="button"
                    onClick={() => handleDelete(doc.id)}
                    className="p-1.5 rounded text-zinc-400 hover:text-red-600"
                    title="Delete"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
};
