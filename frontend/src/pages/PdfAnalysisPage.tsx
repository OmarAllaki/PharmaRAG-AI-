import React, { useEffect, useState } from 'react';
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

export const PdfAnalysisPage: React.FC = () => {
  const { user, activateDemoSession } = useApp();

  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState('');
  const [uploading, setUploading] = useState(false);

  const [pdfDocuments, setPdfDocuments] = useState<DocumentBrief[]>([]);
  const [selectedPdfId, setSelectedPdfId] = useState<string>('');
  const [loadingDocs, setLoadingDocs] = useState(true);

  const [summarizing, setSummarizing] = useState<boolean>(false);
  const [activeSummary, setActiveSummary] = useState<DocumentSummaryResponse | null>(null);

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
      .catch(() => {})
      .finally(() => setLoadingDocs(false));
  };

  useEffect(() => {
    loadPdfDocuments();
  }, []);

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) {
      setError('Veuillez choisir un fichier PDF.');
      return;
    }

    setError(null);
    setUploading(true);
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
      formData.append('version', '1.0');
      formData.append('language', 'fr');

      const created: DocumentDetail = await apiClient.uploadDocument(formData);
      setFile(null);
      setTitle('');
      setPdfAnswer(null);
      loadPdfDocuments(created.id);

      // Automatically generate the French summary right after upload
      setSummarizing(true);
      try {
        const summaryRes = await apiClient.summarizeDocument(created.id, 'fr');
        setActiveSummary(summaryRes);
      } catch {
        // user can click summary manually if needed
      } finally {
        setSummarizing(false);
      }
    } catch {
      setError('Impossible d’analyser ce document PDF. Vérifiez le format du fichier.');
    } finally {
      setUploading(false);
    }
  };

  const handleSummarize = async (docId: string) => {
    if (!docId) return;
    setError(null);
    setSummarizing(true);
    try {
      if (!user) {
        await activateDemoSession('admin');
      }
      const res = await apiClient.summarizeDocument(docId, 'fr');
      setActiveSummary(res);
    } catch {
      setError('Impossible de générer le résumé de ce document.');
    } finally {
      setSummarizing(false);
    }
  };

  const handleQueryPdf = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedPdfId || !pdfQuestion.trim() || queryingPdf) return;

    setError(null);
    setQueryingPdf(true);
    try {
      if (!user) {
        await activateDemoSession('admin');
      }
      const res = await apiClient.queryDocument(selectedPdfId, {
        question: pdfQuestion.trim(),
        language: 'fr',
        retrieval_mode: 'hybrid',
      });
      setPdfAnswer(res);
      setPdfQuestion('');
    } catch {
      setError('Impossible d’interroger ce document pour le moment.');
    } finally {
      setQueryingPdf(false);
    }
  };

  const handleDelete = async (id: string) => {
    try {
      await apiClient.deleteDocument(id);
      setPdfDocuments((prev) => {
        const next = prev.filter((d) => d.id !== id);
        if (selectedPdfId === id) setSelectedPdfId(next[0]?.id || '');
        return next;
      });
      if (activeSummary?.document_id === id) setActiveSummary(null);
      setPdfAnswer(null);
    } catch {
      setError('Impossible de supprimer ce document.');
    }
  };

  return (
    <div className="max-w-3xl mx-auto px-5 py-8 space-y-6">
      <div className="space-y-1.5">
        <h1 className="text-2xl font-semibold text-neutral-900 tracking-tight">
          Analyser une notice en PDF
        </h1>
        <p className="text-sm text-neutral-600">
          Importez une notice de médicament au format PDF pour en lire le résumé ou poser vos
          questions dessus.
        </p>
      </div>

      {error && (
        <div className="rounded-md border border-red-200 bg-red-50 px-4 py-3 text-xs text-red-800">
          {error}
        </div>
      )}

      {/* Simple Upload Box */}
      <form
        onSubmit={handleUpload}
        className="bg-white border border-neutral-200 rounded-md p-6 space-y-4"
      >
        <div className="space-y-2">
          <label className="block text-sm font-medium text-neutral-900">
            Sélectionner une notice en PDF
          </label>
          <input
            type="file"
            accept=".pdf,.docx,.txt"
            onChange={(e) => setFile(e.target.files?.[0] || null)}
            className="block w-full text-sm text-neutral-600 file:mr-4 file:py-2 file:px-4 file:rounded file:border file:border-neutral-300 file:text-xs file:font-medium file:bg-neutral-50 file:text-neutral-800 hover:file:bg-neutral-100"
          />
        </div>

        <div>
          <label className="block text-xs font-medium text-neutral-600 mb-1">
            Titre du document (facultatif)
          </label>
          <input
            type="text"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Ex : Notice Doliprane 1000 mg"
            className="w-full px-3.5 py-2 rounded border border-neutral-300 bg-white text-sm focus:outline-none focus:border-neutral-900"
          />
        </div>

        <button
          type="submit"
          disabled={uploading || !file}
          className="px-4 py-2 rounded bg-neutral-900 hover:bg-neutral-800 text-white text-xs font-medium disabled:opacity-45 transition-colors"
        >
          {uploading ? 'Importation en cours...' : 'Importer la notice'}
        </button>
      </form>

      {/* Active Uploaded PDF Workspace */}
      {!loadingDocs && pdfDocuments.length > 0 && (
        <section className="bg-white border border-neutral-200 rounded-md p-6 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-neutral-200">
            <div className="flex-1 min-w-[200px]">
              <label className="block text-xs text-neutral-500 mb-1">Document sélectionné</label>
              <select
                value={selectedPdfId}
                onChange={(e) => {
                  setSelectedPdfId(e.target.value);
                  setActiveSummary(null);
                  setPdfAnswer(null);
                }}
                className="w-full px-3 py-2 rounded border border-neutral-300 bg-white text-sm font-medium"
              >
                {pdfDocuments.map((doc) => (
                  <option key={doc.id} value={doc.id}>
                    {doc.title}
                  </option>
                ))}
              </select>
            </div>

            <div className="flex items-center gap-2 pt-4">
              <button
                type="button"
                disabled={summarizing || !selectedPdfId}
                onClick={() => handleSummarize(selectedPdfId)}
                className="px-3.5 py-2 rounded border border-neutral-300 hover:border-neutral-500 text-xs font-medium text-neutral-800 transition-colors"
              >
                {summarizing ? 'Résumé en cours...' : 'Afficher le résumé'}
              </button>

              {selectedPdfId && (
                <button
                  type="button"
                  onClick={() => handleDelete(selectedPdfId)}
                  className="px-3 py-2 rounded text-xs text-neutral-500 hover:text-red-700"
                >
                  Supprimer
                </button>
              )}
            </div>
          </div>

          {activeSummary && (
            <div className="space-y-2 pb-4 border-b border-neutral-200">
              <h2 className="text-sm font-semibold text-neutral-900">
                Résumé — {activeSummary.document_title}
              </h2>
              <MarkdownRenderer content={activeSummary.executive_summary} />
            </div>
          )}

          {/* Question Input on This PDF */}
          <div className="space-y-3">
            <h2 className="text-sm font-semibold text-neutral-900">
              Poser une question sur ce PDF
            </h2>

            <form onSubmit={handleQueryPdf} className="flex flex-col sm:flex-row gap-2">
              <input
                type="text"
                value={pdfQuestion}
                onChange={(e) => setPdfQuestion(e.target.value)}
                disabled={queryingPdf}
                placeholder="Ex : Quelles sont les contre-indications indiquées dans ce document ?"
                className="flex-1 px-3.5 py-2 rounded border border-neutral-300 bg-white text-sm focus:outline-none focus:border-neutral-900"
              />
              <button
                type="submit"
                disabled={queryingPdf || !pdfQuestion.trim()}
                className="px-4 py-2 rounded bg-neutral-900 hover:bg-neutral-800 text-white text-xs font-medium disabled:opacity-45 transition-colors"
              >
                {queryingPdf ? 'Recherche...' : 'Envoyer'}
              </button>
            </form>

            {pdfAnswer && (
              <div className="pt-3 border-t border-neutral-100 space-y-2">
                <p className="text-xs font-medium text-neutral-500">{pdfAnswer.question}</p>
                <MarkdownRenderer content={pdfAnswer.answer} />
                <CitationDrawer citations={pdfAnswer.citations} />
              </div>
            )}
          </div>
        </section>
      )}
    </div>
  );
};
