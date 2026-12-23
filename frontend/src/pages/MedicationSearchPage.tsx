import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  Bot,
  Check,
  FileText,
  GitCompare,
  Loader2,
  Pill,
  Plus,
  Search,
} from 'lucide-react';
import { apiClient } from '../api/client';
import { useApp } from '../context/AppContext';
import type { Medication } from '../types';

export const MedicationSearchPage: React.FC = () => {
  const { compareIds, toggleCompareMedication, t } = useApp();
  const navigate = useNavigate();

  const [query, setQuery] = useState('');
  const [authority, setAuthority] = useState('ALL');
  const [medications, setMedications] = useState<Medication[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const timer = setTimeout(() => {
      setLoading(true);
      apiClient
        .searchMedications({ q: query, authority })
        .then(setMedications)
        .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load medications'))
        .finally(() => setLoading(false));
    }, 180);
    return () => clearTimeout(timer);
  }, [query, authority]);

  const authorities = ['ALL', 'ANSM', 'EMA', 'FDA', 'WHO', 'MOROCCO_MOH', 'LEAFLET'];

  return (
    <div className="space-y-6 animate-fade-in">
      <div className="rounded-3xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-6 shadow-sm space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-2xl font-extrabold text-slate-900 dark:text-white flex items-center gap-2.5">
              <Pill className="w-6 h-6 text-sky-600 dark:text-teal-400" />
              {t(
                'Medication Monograph Directory',
                'Référentiel des Médicaments',
                'دليل الأدوية والمواد الفعالة'
              )}
            </h1>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
              {t(
                'Search by brand name (e.g. Doliprane, Advil), generic INN (Paracetamol, Amoxicillin), or active ingredient.',
                'Recherchez par nom commercial (Doliprane, Clamoxyl), DCI (Paracétamol, Ibuprofène) ou substance active.',
                'ابحث بالاسم التجاري أو الاسم العلمي أو المادة الفعالة.'
              )}
            </p>
          </div>

          {compareIds.length >= 2 && (
            <button
              type="button"
              onClick={() => navigate('/compare')}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-gradient-to-r from-sky-600 to-teal-500 text-white text-xs font-bold shadow-sm"
            >
              <GitCompare className="w-4 h-4" />
              {t(
                `Compare Selected (${compareIds.length})`,
                `Comparer la Sélection (${compareIds.length})`,
                `مقارنة المختارة (${compareIds.length})`
              )}
            </button>
          )}
        </div>

        {/* Search Input */}
        <div className="relative">
          <Search className="w-4 h-4 text-slate-400 absolute start-4 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={t(
              'Search brand name, generic name, or active ingredient...',
              'Rechercher un nom commercial, générique ou principe actif...',
              'ابحث عن اسم الدواء أو المادة الفعالة...'
            )}
            className="w-full ps-11 pe-4 py-3 rounded-2xl border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-sm focus:outline-none focus:ring-2 focus:ring-sky-500"
          />
        </div>

        {/* Authority Filter Pills */}
        <div className="flex flex-wrap gap-2">
          {authorities.map((auth) => (
            <button
              key={auth}
              type="button"
              onClick={() => setAuthority(auth)}
              className={`px-3 py-1.5 rounded-xl text-xs font-semibold transition ${
                authority === auth
                  ? 'bg-sky-600 text-white shadow-xs'
                  : 'bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 hover:bg-slate-200 dark:hover:bg-slate-700'
              }`}
            >
              {auth === 'ALL' ? t('All Sources', 'Toutes Sources', 'الكل') : auth}
            </button>
          ))}
        </div>
      </div>

      {error && (
        <div className="rounded-2xl bg-rose-50 dark:bg-rose-950/50 border border-rose-200 p-4 text-xs text-rose-700">
          {error}
        </div>
      )}

      {loading ? (
        <div className="py-16 flex items-center justify-center gap-2 text-sm text-slate-500">
          <Loader2 className="w-5 h-5 animate-spin text-sky-600" />
          {t('Searching pharmaceutical database...', 'Recherche en cours...', 'جاري البحث...')}
        </div>
      ) : medications.length === 0 ? (
        <div className="rounded-3xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-12 text-center space-y-2">
          <p className="font-bold text-slate-800 dark:text-slate-100">
            {t('No matching medications found', 'Aucun médicament trouvé', 'لم يتم العثور على أدوية مطابقة')}
          </p>
          <p className="text-xs text-slate-500">
            {t(
              'You can upload a new official PDF, DOCX, or TXT leaflet in Document Upload to index it automatically.',
              'Vous pouvez importer une nouvelle notice officielle dans le module Importer Notice.',
              'يمكنك رفع نشرة دوائية جديدة في قسم رفع الوثائق لفهرستها تلقائياً.'
            )}
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {medications.map((med) => {
            const inCompare = compareIds.includes(med.id);
            return (
              <div
                key={med.id}
                className="rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-5 shadow-xs hover:shadow-md transition flex flex-col justify-between space-y-4"
              >
                <div className="space-y-2.5">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <h2 className="font-extrabold text-lg text-slate-900 dark:text-white">
                        {med.brand_name}
                      </h2>
                      <p className="text-xs font-medium text-sky-600 dark:text-teal-400">
                        {med.generic_name}
                      </p>
                    </div>
                    <span className="px-2.5 py-1 rounded-lg text-[11px] font-bold bg-sky-100 text-sky-800 dark:bg-sky-900/50 dark:text-sky-300">
                      {med.primary_source_authority}
                    </span>
                  </div>

                  <p className="text-[11px] font-semibold text-slate-500 dark:text-slate-400">
                    {med.therapeutic_class} • {med.dosage_forms}
                  </p>

                  <div className="flex flex-wrap gap-1.5">
                    {med.active_ingredients.map((ing, i) => (
                      <span
                        key={i}
                        className="px-2 py-0.5 rounded-md bg-teal-50 dark:bg-teal-950/60 text-teal-800 dark:text-teal-200 border border-teal-200/70 dark:border-teal-800 text-[11px] font-medium"
                      >
                        {ing}
                      </span>
                    ))}
                  </div>

                  <p className="text-xs text-slate-600 dark:text-slate-300 line-clamp-3 leading-relaxed">
                    {med.indications}
                  </p>
                </div>

                <div className="pt-3 border-t border-slate-100 dark:border-slate-800 flex flex-wrap items-center justify-between gap-2">
                  <Link
                    to={`/medications/${med.id}`}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-sky-600 hover:bg-sky-700 text-white text-xs font-semibold transition"
                  >
                    <FileText className="w-3.5 h-3.5" />
                    {t('Details', 'Monographie', 'التفاصيل')}
                  </Link>

                  <div className="flex items-center gap-1.5">
                    <Link
                      to={`/assistant?q=${encodeURIComponent(
                        `What are the indications, contraindications, and precautions for ${med.brand_name} (${med.generic_name})?`
                      )}&med=${med.id}`}
                      className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 hover:border-sky-400 text-xs font-medium text-slate-700 dark:text-slate-300 transition"
                    >
                      <Bot className="w-3.5 h-3.5 text-teal-500" />
                      AI
                    </Link>

                    <button
                      type="button"
                      onClick={() => toggleCompareMedication(med.id)}
                      className={`inline-flex items-center gap-1 px-2.5 py-1.5 rounded-xl text-xs font-semibold border transition ${
                        inCompare
                          ? 'bg-teal-600 text-white border-teal-600'
                          : 'border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-300 hover:border-teal-500'
                      }`}
                    >
                      {inCompare ? <Check className="w-3.5 h-3.5" /> : <Plus className="w-3.5 h-3.5" />}
                      {t('Compare', 'Comparer', 'قارن')}
                    </button>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};
