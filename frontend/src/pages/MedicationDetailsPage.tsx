import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowLeft,
  Bot,
  ExternalLink,
  FileCheck2,
  GitCompare,
  Loader2,
  Pill,
  ShieldAlert,
} from 'lucide-react';
import { apiClient } from '../api/client';
import { useApp } from '../context/AppContext';
import type { Medication } from '../types';

export const MedicationDetailsPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const { toggleCompareMedication, compareIds, t } = useApp();
  const navigate = useNavigate();

  const [medication, setMedication] = useState<Medication | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!id) return;
    setLoading(true);
    apiClient
      .getMedication(id)
      .then(setMedication)
      .catch((err) => setError(err instanceof Error ? err.message : 'Medication not found'))
      .finally(() => setLoading(false));
  }, [id]);

  if (loading) {
    return (
      <div className="py-20 flex items-center justify-center gap-2 text-sm text-slate-500">
        <Loader2 className="w-5 h-5 animate-spin text-sky-600" />
        {t('Loading official monograph...', 'Chargement de la monographie...', 'جاري تحميل البيانات...')}
      </div>
    );
  }

  if (error || !medication) {
    return (
      <div className="rounded-3xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-10 text-center space-y-3">
        <p className="font-bold text-rose-600">{error || 'Medication not found'}</p>
        <Link to="/medications" className="text-xs font-semibold text-sky-600 underline">
          {t('Back to Medication Directory', 'Retour aux médicaments', 'العودة إلى قائمة الأدوية')}
        </Link>
      </div>
    );
  }

  const sections = [
    {
      title: t('Therapeutic Indications', 'Indications Thérapeutiques', 'دواعي الاستعمال'),
      body: medication.indications,
      accent: 'border-sky-500',
    },
    {
      title: t(
        'Documented Posology & Reference Dosages (Informational Only)',
        'Posologie Documentée dans la Notice (À titre informatif uniquement)',
        'الجرعات المرجعية الموثقة في النشرة الرسمية (للمعلومات فقط)'
      ),
      body: medication.posology,
      accent: 'border-teal-500',
    },
    {
      title: t('Contraindications', 'Contre-indications', 'موانع الاستعمال'),
      body: medication.contraindications,
      accent: 'border-rose-500',
    },
    {
      title: t('Special Warnings & Precautions', 'Mises en Garde et Précautions', 'التحذيرات والاحتياطات'),
      body: medication.warnings_precautions,
      accent: 'border-amber-500',
    },
    {
      title: t('Documented Drug Interactions', 'Interactions Médicamenteuses', 'التفاعلات الدوائية'),
      body: medication.interactions,
      accent: 'border-orange-500',
    },
    {
      title: t('Known Side Effects & Adverse Reactions', 'Effets Indésirables Connus', 'الأعراض الجانبية المعروفة'),
      body: medication.side_effects,
      accent: 'border-indigo-500',
    },
  ];

  const isSelectedForCompare = compareIds.includes(medication.id);

  return (
    <div className="space-y-6 animate-fade-in">
      <Link
        to="/medications"
        className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-600 dark:text-slate-400 hover:text-sky-600"
      >
        <ArrowLeft className="w-4 h-4 rtl:rotate-180" />
        {t('Back to Medication Search', 'Retour à la recherche', 'العودة إلى البحث')}
      </Link>

      {/* Header Card */}
      <div className="rounded-3xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-6 lg:p-8 shadow-sm">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="space-y-2">
            <div className="flex items-center gap-2.5">
              <span className="px-2.5 py-1 rounded-lg text-xs font-bold bg-sky-100 text-sky-800 dark:bg-sky-900/60 dark:text-sky-200">
                {medication.primary_source_authority}
              </span>
              <span className="text-xs font-medium text-slate-500 dark:text-slate-400">
                {medication.therapeutic_class}
              </span>
            </div>
            <h1 className="text-3xl font-extrabold text-slate-900 dark:text-white flex items-center gap-2.5">
              <Pill className="w-7 h-7 text-teal-500" />
              {medication.brand_name}
            </h1>
            <p className="text-sm font-semibold text-sky-600 dark:text-teal-400">
              {t('Generic Name (INN):', 'Dénomination Commune (DCI) :', 'الاسم العلمي:')} {medication.generic_name}
            </p>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              {t('Dosage Forms:', 'Formes pharmaceutiques :', 'الأشكال الصيدلانية:')} {medication.dosage_forms}
            </p>
            <div className="flex flex-wrap gap-2 pt-1">
              {medication.active_ingredients.map((ing, idx) => (
                <span
                  key={idx}
                  className="px-3 py-1 rounded-full text-xs font-semibold bg-teal-50 dark:bg-teal-950/60 text-teal-800 dark:text-teal-200 border border-teal-200 dark:border-teal-800"
                >
                  {ing}
                </span>
              ))}
            </div>
          </div>

          <div className="flex flex-wrap gap-2.5">
            <Link
              to={`/assistant?q=${encodeURIComponent(
                `Summarize key precautions, contraindications, and interactions of ${medication.brand_name} (${medication.generic_name}).`
              )}&med=${medication.id}`}
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-gradient-to-r from-sky-600 to-teal-500 text-white text-xs font-bold shadow-sm hover:opacity-95 transition"
            >
              <Bot className="w-4 h-4" />
              {t('Ask AI About This Medication', 'Interroger l’IA sur ce Médicament', 'اسأل الذكاء الاصطناعي عن هذا الدواء')}
            </Link>

            <button
              type="button"
              onClick={() => {
                if (!isSelectedForCompare) toggleCompareMedication(medication.id);
                navigate('/compare');
              }}
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 hover:border-teal-500 text-xs font-bold transition"
            >
              <GitCompare className="w-4 h-4 text-teal-500" />
              {t('Compare Medication', 'Comparer', 'مقارنة مع دواء آخر')}
            </button>
          </div>
        </div>
      </div>

      {/* Clinical Monograph Sections */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        {sections.map((sec, idx) => (
          <div
            key={idx}
            className={`rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 border-s-4 ${sec.accent} p-5 shadow-xs space-y-2`}
          >
            <h2 className="text-sm font-bold text-slate-900 dark:text-white flex items-center gap-2">
              {sec.accent.includes('rose') || sec.accent.includes('amber') ? (
                <AlertTriangle className="w-4 h-4 text-amber-500" />
              ) : (
                <ShieldAlert className="w-4 h-4 text-sky-600 dark:text-teal-400" />
              )}
              {sec.title}
            </h2>
            <p className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed whitespace-pre-line">
              {sec.body || t('Not specified in indexed leaflet.', 'Non spécifié dans la notice.', 'غير محدد في النشرة المفهرسة.')}
            </p>
          </div>
        ))}
      </div>

      {/* Linked Official Source Documents */}
      <div className="rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-6 space-y-3">
        <h2 className="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
          <FileCheck2 className="w-5 h-5 text-teal-500" />
          {t(
            'Indexed Official Reference Documents',
            'Documents Officiels de Référence Indexés',
            'الوثائق المرجعية الرسمية المفهرسة'
          )}
        </h2>
        <div className="divide-y divide-slate-100 dark:divide-slate-800">
          {medication.documents.map((doc) => (
            <div key={doc.id} className="py-3 flex flex-wrap items-center justify-between gap-3 text-xs">
              <div>
                <p className="font-bold text-slate-800 dark:text-slate-100">{doc.title}</p>
                <p className="text-slate-500 dark:text-slate-400">
                  Authority: <strong>{doc.source_authority}</strong> • Version: <strong>{doc.version}</strong> • Published: <strong>{doc.publication_date}</strong> • Chunks Indexed: <strong>{doc.chunk_count}</strong>
                </p>
              </div>
              <Link
                to={`/summarize?doc=${doc.id}`}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-sky-50 dark:bg-sky-950/60 text-sky-700 dark:text-teal-300 font-semibold hover:bg-sky-100 transition"
              >
                {t('View AI Summary', 'Synthèse IA', 'ملخص الوثيقة')}
                <ExternalLink className="w-3.5 h-3.5" />
              </Link>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
