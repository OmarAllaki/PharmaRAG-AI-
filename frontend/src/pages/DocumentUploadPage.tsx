import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  CheckCircle2,
  FileSearch,
  FileText,
  FileUp,
  Loader2,
  Trash2,
  UploadCloud,
} from 'lucide-react';
import { apiClient } from '../api/client';
import { useApp } from '../context/AppContext';
import type { DocumentBrief, DocumentDetail, Language } from '../types';

export const DocumentUploadPage: React.FC = () => {
  const { user, language, t } = useApp();
  const navigate = useNavigate();

  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState('');
  const [sourceAuthority, setSourceAuthority] = useState('LEAFLET');
  const [publicationDate, setPublicationDate] = useState('2025-05-01');
  const [version, setVersion] = useState('v1.0');
  const [docLanguage, setDocLanguage] = useState<Language>(language);
  const [sourceUrl, setSourceUrl] = useState('');

  const [uploading, setUploading] = useState(false);
  const [uploadedResult, setUploadedResult] = useState<DocumentDetail | null>(null);
  const [documents, setDocuments] = useState<DocumentBrief[]>([]);
  const [loadingDocs, setLoadingDocs] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadDocuments = () => {
    setLoadingDocs(true);
    apiClient
      .listDocuments()
      .then(setDocuments)
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to fetch documents'))
      .finally(() => setLoadingDocs(false));
  };

  useEffect(() => {
    loadDocuments();
  }, []);

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!user) {
      navigate('/auth');
      return;
    }
    if (!file) {
      setError('Please select a PDF, DOCX, or TXT pharmaceutical file.');
      return;
    }

    setError(null);
    setUploading(true);
    setUploadedResult(null);

    const formData = new FormData();
    formData.append('file', file);
    if (title.trim()) formData.append('title', title.trim());
    formData.append('source_authority', sourceAuthority);
    formData.append('publication_date', publicationDate);
    formData.append('version', version);
    formData.append('language', docLanguage);
    if (sourceUrl.trim()) formData.append('source_url', sourceUrl.trim());

    try {
      const created = await apiClient.uploadDocument(formData);
      setUploadedResult(created);
      setFile(null);
      setTitle('');
      loadDocuments();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Document ingestion failed');
    } finally {
      setUploading(false);
    }
  };

  const handleDelete = async (id: string) => {
    if (!user) {
      navigate('/auth');
      return;
    }
    try {
      await apiClient.deleteDocument(id);
      setDocuments((prev) => prev.filter((d) => d.id !== id));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not delete document');
    }
  };

  return (
    <div className="space-y-6 animate-fade-in">
      <div className="grid grid-cols-1 lg:grid-cols-5 gap-6">
        {/* Upload Form */}
        <div className="lg:col-span-3 rounded-3xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-6 shadow-sm space-y-5">
          <div>
            <h1 className="text-2xl font-extrabold text-slate-900 dark:text-white flex items-center gap-2.5">
              <FileUp className="w-6 h-6 text-sky-600 dark:text-teal-400" />
              {t(
                'Pharmaceutical Document Ingestion',
                'Ingestion de Notices Pharmaceutiques',
                'رفع وفهرسة الوثائق الدوائية'
              )}
            </h1>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
              {t(
                'Upload official PDF, DOCX, or TXT medication leaflets. The pipeline extracts active ingredients, dosages, contraindications, chunks sections contextually, and indexes vectors into pgvector.',
                'Importez des fichiers PDF, DOCX ou TXT. Le pipeline extrait les substances actives, posologies, contre-indications et génère les embeddings vectoriels.',
                'ارفع ملفات PDF أو DOCX أو TXT لاستخراج البيانات الدوائية وتقسيمها وفهرستها في قاعدة البيانات المتجهة.'
              )}
            </p>
          </div>

          {!user && (
            <div className="rounded-xl bg-amber-50 dark:bg-amber-950/50 border border-amber-200 dark:border-amber-800 p-3 text-xs text-amber-800 dark:text-amber-200">
              {t(
                'Please sign in before uploading pharmaceutical documents.',
                'Veuillez vous connecter avant d’importer un document.',
                'يرجى تسجيل الدخول لرفع الوثائق الدوائية.'
              )}{' '}
              <Link to="/auth" className="font-bold underline">
                {t('Sign In', 'Connexion', 'تسجيل الدخول')}
              </Link>
            </div>
          )}

          {error && (
            <div className="rounded-xl bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-800 p-3 text-xs text-rose-700 dark:text-rose-300">
              {error}
            </div>
          )}

          <form onSubmit={handleUpload} className="space-y-4">
            <label className="block cursor-pointer rounded-2xl border-2 border-dashed border-sky-300 dark:border-sky-800 hover:border-teal-500 bg-sky-50/40 dark:bg-slate-950/60 p-6 text-center transition">
              <UploadCloud className="w-9 h-9 mx-auto text-sky-600 dark:text-teal-400 mb-2" />
              <p className="text-sm font-bold text-slate-800 dark:text-slate-100">
                {file
                  ? file.name
                  : t(
                      'Click to choose a PDF, DOCX, or TXT leaflet',
                      'Cliquez pour sélectionner une notice PDF, DOCX ou TXT',
                      'انقر لاختيار ملف PDF أو DOCX أو TXT'
                    )}
              </p>
              <p className="text-[11px] text-slate-500 mt-1">
                {file
                  ? `${(file.size / 1024).toFixed(1)} KB`
                  : 'Supported formats: .pdf, .docx, .txt (Max 20 MB)'}
              </p>
              <input
                type="file"
                accept=".pdf,.docx,.txt"
                onChange={(e) => setFile(e.target.files?.[0] || null)}
                className="hidden"
              />
            </label>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
              <div className="sm:col-span-2">
                <label className="block text-xs font-semibold mb-1">
                  {t('Document Title (Optional)', 'Titre du Document (Optionnel)', 'عنوان الوثيقة (اختياري)')}
                </label>
                <input
                  type="text"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="e.g., Augmentin 1g/125mg — Official ANSM Leaflet"
                  className="w-full px-3.5 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-xs"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold mb-1">
                  {t('Source Authority', 'Autorité Source', 'الهيئة المرجعية')}
                </label>
                <select
                  value={sourceAuthority}
                  onChange={(e) => setSourceAuthority(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-xs"
                >
                  <option value="LEAFLET">Official Medication Leaflet</option>
                  <option value="ANSM">ANSM (France)</option>
                  <option value="EMA">EMA (European Medicines Agency)</option>
                  <option value="FDA">FDA (United States)</option>
                  <option value="WHO">WHO (World Health Organization)</option>
                  <option value="MOROCCO_MOH">Moroccan Ministry of Health (DMP)</option>
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold mb-1">
                  {t('Document Language', 'Langue', 'لغة الوثيقة')}
                </label>
                <select
                  value={docLanguage}
                  onChange={(e) => setDocLanguage(e.target.value as Language)}
                  className="w-full px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-xs"
                >
                  <option value="en">English</option>
                  <option value="fr">Français</option>
                  <option value="ar">العربية</option>
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold mb-1">
                  {t('Publication Date', 'Date de Publication', 'تاريخ النشر')}
                </label>
                <input
                  type="date"
                  value={publicationDate}
                  onChange={(e) => setPublicationDate(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-xs"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold mb-1">
                  {t('Version / Reference ID', 'Version / Référence', 'الإصدار / الرقم المرجعي')}
                </label>
                <input
                  type="text"
                  value={version}
                  onChange={(e) => setVersion(e.target.value)}
                  placeholder="RCP-2025.2"
                  className="w-full px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-xs"
                />
              </div>

              <div className="sm:col-span-2">
                <label className="block text-xs font-semibold mb-1">
                  {t('Official Reference URL (Optional)', 'URL Officielle (Optionnel)', 'رابط المصدر الرسمي (اختياري)')}
                </label>
                <input
                  type="url"
                  value={sourceUrl}
                  onChange={(e) => setSourceUrl(e.target.value)}
                  placeholder="https://base-donnees-publique.medicaments.gouv.fr/..."
                  className="w-full px-3.5 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-xs"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={uploading || !file}
              className="w-full py-3 rounded-xl bg-gradient-to-r from-sky-600 to-teal-500 hover:from-sky-700 hover:to-teal-600 text-white font-bold text-xs flex items-center justify-center gap-2 disabled:opacity-50 transition shadow-sm"
            >
              {uploading ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" />
                  {t(
                    'Extracting Entities, Chunking & Generating Vector Embeddings...',
                    'Extraction, découpage intelligent et indexation vectorielle en cours...',
                    'جاري استخراج البيانات وتوليد التضمينات المتجهة...'
                  )}
                </>
              ) : (
                <>
                  <FileUp className="w-4 h-4" />
                  {t(
                    'Ingest & Index into Vector Knowledge Base',
                    'Ingérer et Indexer dans la Base Vectorielle',
                    'معالجة وفهرسة الوثيقة'
                  )}
                </>
              )}
            </button>
          </form>
        </div>

        {/* Extraction Result Preview */}
        <div className="lg:col-span-2 rounded-3xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-6 shadow-sm space-y-4">
          <h2 className="text-base font-bold text-slate-900 dark:text-white">
            {t('RAG Ingestion Pipeline Status', 'État du Pipeline RAG', 'نتيجة المعالجة الذكية')}
          </h2>

          {uploadedResult ? (
            <div className="space-y-3 text-xs">
              <div className="rounded-xl bg-emerald-50 dark:bg-emerald-950/50 border border-emerald-200 dark:border-emerald-800 p-3 flex items-center gap-2 text-emerald-800 dark:text-emerald-200 font-semibold">
                <CheckCircle2 className="w-4 h-4 shrink-0" />
                <span>
                  Indexed {uploadedResult.chunk_count} contextual vector chunks ({uploadedResult.source_authority})
                </span>
              </div>

              <div className="space-y-1.5 rounded-xl bg-slate-50 dark:bg-slate-950 p-3.5 border border-slate-200 dark:border-slate-800">
                <p>
                  <strong>Title:</strong> {uploadedResult.title}
                </p>
                <p>
                  <strong>Extracted Brand:</strong>{' '}
                  {uploadedResult.extracted_metadata?.brand_name || 'N/A'}
                </p>
                <p>
                  <strong>Generic / INN:</strong>{' '}
                  {uploadedResult.extracted_metadata?.generic_name || 'N/A'}
                </p>
                <p>
                  <strong>Active Ingredients:</strong>{' '}
                  {(uploadedResult.extracted_metadata?.active_ingredients || []).join(', ') || 'N/A'}
                </p>
                <p>
                  <strong>Detected Dosages:</strong>{' '}
                  {(uploadedResult.extracted_metadata?.dosages || []).join(', ') || 'None detected'}
                </p>
              </div>

              <div className="flex gap-2">
                <Link
                  to={`/summarize?doc=${uploadedResult.id}`}
                  className="flex-1 py-2 px-3 rounded-xl bg-sky-600 text-white text-center font-semibold"
                >
                  {t('Generate Clinical Summary', 'Synthétiser', 'تلخيص الوثيقة')}
                </Link>
                {uploadedResult.medication_id && (
                  <Link
                    to={`/medications/${uploadedResult.medication_id}`}
                    className="py-2 px-3 rounded-xl border border-slate-300 dark:border-slate-700 font-semibold"
                  >
                    {t('View Medication', 'Voir Fiche', 'عرض الدواء')}
                  </Link>
                )}
              </div>
            </div>
          ) : (
            <div className="space-y-2.5 text-xs text-slate-500 dark:text-slate-400">
              <p>
                {t(
                  'Every uploaded leaflet passes through 5 automated verification stages:',
                  'Chaque document importé traverse 5 étapes automatisées :',
                  'تمر كل وثيقة مرفوعة عبر 5 مراحل معالجة آلية:'
                )}
              </p>
              <ol className="space-y-2 ps-1">
                <li>1. Clean text extraction (PDF multi-page, DOCX paragraphs/tables, TXT UTF-8)</li>
                <li>2. Canonical pharmaceutical section parser (Indications, Posology, Contraindications, Interactions, Side Effects)</li>
                <li>3. Structured medication & dosage entity extraction</li>
                <li>4. Contextual section-aware chunking (`750` chars, `120` overlap)</li>
                <li>5. Multilingual 384-d embedding & `pgvector` indexing</li>
              </ol>
            </div>
          )}
        </div>
      </div>

      {/* Indexed Repository Table */}
      <div className="rounded-3xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-6 shadow-sm space-y-4">
        <h2 className="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
          <FileText className="w-5 h-5 text-teal-500" />
          {t(
            `Indexed Pharmaceutical Documents (${documents.length})`,
            `Documents Pharmaceutiques Indexés (${documents.length})`,
            `الوثائق الدوائية المفهرسة (${documents.length})`
          )}
        </h2>

        {loadingDocs ? (
          <div className="py-8 flex items-center justify-center gap-2 text-xs text-slate-500">
            <Loader2 className="w-4 h-4 animate-spin" /> Loading repository...
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-start">
              <thead>
                <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-500">
                  <th className="py-2.5 px-3 text-start">Document Title</th>
                  <th className="py-2.5 px-3 text-start">Authority</th>
                  <th className="py-2.5 px-3 text-start">Version & Date</th>
                  <th className="py-2.5 px-3 text-start">Chunks</th>
                  <th className="py-2.5 px-3 text-end">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
                {documents.map((doc) => (
                  <tr key={doc.id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                    <td className="py-3 px-3 font-semibold text-slate-800 dark:text-slate-100">
                      {doc.title}
                      <span className="block text-[11px] font-normal text-slate-400">
                        {doc.filename} ({doc.file_type.toUpperCase()})
                      </span>
                    </td>
                    <td className="py-3 px-3">
                      <span className="px-2 py-0.5 rounded bg-sky-100 text-sky-800 dark:bg-sky-900/50 dark:text-sky-300 font-bold">
                        {doc.source_authority}
                      </span>
                    </td>
                    <td className="py-3 px-3 text-slate-500">
                      {doc.version} • {doc.publication_date}
                    </td>
                    <td className="py-3 px-3 font-semibold">{doc.chunk_count}</td>
                    <td className="py-3 px-3 text-end space-x-2 rtl:space-x-reverse">
                      <Link
                        to={`/summarize?doc=${doc.id}`}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-teal-50 dark:bg-teal-950/60 text-teal-700 dark:text-teal-300 font-semibold hover:bg-teal-100"
                      >
                        <FileSearch className="w-3.5 h-3.5" />
                        {t('Summarize', 'Synthèse', 'تلخيص')}
                      </Link>
                      {user?.role === 'admin' && (
                        <button
                          type="button"
                          onClick={() => handleDelete(doc.id)}
                          className="inline-flex items-center p-1.5 rounded-lg text-rose-500 hover:bg-rose-50 dark:hover:bg-rose-950/40"
                          title="Delete document"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};
