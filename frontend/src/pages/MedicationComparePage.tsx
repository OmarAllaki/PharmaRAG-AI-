import React, { useEffect, useState } from 'react';
import { AlertTriangle, Check, GitCompare, Loader2, Trash2 } from 'lucide-react';
import { apiClient } from '../api/client';
import { CitationList } from '../components/CitationList';
import { MarkdownRenderer } from '../components/MarkdownRenderer';
import { useApp } from '../context/AppContext';
import type { Medication, MedicationCompareResponse } from '../types';

export const MedicationComparePage: React.FC = () => {
  const { compareIds, toggleCompareMedication, clearCompare, language, t } = useApp();

  const [allMeds, setAllMeds] = useState<Medication[]>([]);
  const [comparison, setComparison] = useState<MedicationCompareResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiClient
      .searchMedications()
      .then((meds) => {
        setAllMeds(meds);
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load medications'));
  }, []);

  const runComparison = async () => {
    if (compareIds.length < 2) {
      setError('Please select 2 or 3 medications to compare.');
      return;
    }
    setError(null);
    setLoading(true);
    try {
      const res = await apiClient.compareMedications(compareIds, language);
      setComparison(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Comparison failed');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (compareIds.length >= 2) {
      runComparison();
    } else {
      setComparison(null);
    }
  }, [compareIds, language]);

  return (
    <div className="space-y-6 animate-fade-in">
      <div className="rounded-3xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-6 shadow-sm space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-2xl font-extrabold text-slate-900 dark:text-white flex items-center gap-2.5">
              <GitCompare className="w-6 h-6 text-sky-600 dark:text-teal-400" />
              {t(
                'Clinical Medication Comparison',
                'Comparateur Clinique de Médicaments',
                'مقارنة الأدوية والتفاعلات السريرية'
              )}
            </h1>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
              {t(
                'Select 2 to 3 medications to compare active ingredients, indications, contraindications, adverse effects, warnings, and cross-interactions.',
                'Sélectionnez 2 à 3 médicaments pour comparer substances actives, indications, contre-indications, effets indésirables et interactions.',
                'اختر دواءين أو 3 أدوية لمقارنة المواد الفعالة ودواعي وموانع الاستعمال والأعراض الجانبية والتفاعلات.'
              )}
            </p>
          </div>

          {compareIds.length > 0 && (
            <button
              type="button"
              onClick={clearCompare}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 text-xs font-semibold text-slate-600 dark:text-slate-300 hover:text-rose-600 transition"
            >
              <Trash2 className="w-3.5 h-3.5" />
              {t('Clear Selection', 'Réinitialiser', 'مسح الاختيار')}
            </button>
          )}
        </div>

        {/* Medication Selector Chips */}
        <div className="flex flex-wrap gap-2">
          {allMeds.map((med) => {
            const selected = compareIds.includes(med.id);
            return (
              <button
                key={med.id}
                type="button"
                onClick={() => toggleCompareMedication(med.id)}
                className={`inline-flex items-center gap-2 px-3.5 py-2 rounded-xl text-xs font-semibold border transition ${
                  selected
                    ? 'bg-gradient-to-r from-sky-600 to-teal-500 text-white border-transparent shadow-xs'
                    : 'bg-slate-50 dark:bg-slate-950 border-slate-200 dark:border-slate-800 text-slate-700 dark:text-slate-300 hover:border-sky-400'
                }`}
              >
                {selected && <Check className="w-3.5 h-3.5" />}
                <span>{med.brand_name}</span>
                <span className="opacity-75 text-[11px]">({med.generic_name})</span>
              </button>
            );
          })}
        </div>

        {error && (
          <div className="rounded-xl bg-rose-50 dark:bg-rose-950/50 border border-rose-200 p-3 text-xs text-rose-700">
            {error}
          </div>
        )}
      </div>

      {loading && (
        <div className="py-16 flex items-center justify-center gap-2 text-sm text-slate-500">
          <Loader2 className="w-5 h-5 animate-spin text-sky-600" />
          {t('Generating side-by-side comparison...', 'Comparaison en cours...', 'جاري إعداد المقارنة...')}
        </div>
      )}

      {!loading && compareIds.length < 2 && (
        <div className="rounded-3xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-12 text-center text-xs text-slate-500">
          {t(
            'Select at least 2 medications above to generate a side-by-side clinical comparison matrix.',
            'Sélectionnez au moins 2 médicaments ci-dessus pour afficher le tableau comparatif.',
            'يرجى اختيار دواءين على الأقل من القائمة أعلاه لعرض جدول المقارنة.'
          )}
        </div>
      )}

      {comparison && !loading && (
        <div className="space-y-6">
          {/* Interaction Warning Banner */}
          {comparison.interaction_alert && (
            <div className="rounded-2xl bg-amber-50 dark:bg-amber-950/50 border border-amber-300 dark:border-amber-800 p-4 flex items-start gap-3 text-xs text-amber-900 dark:text-amber-200">
              <AlertTriangle className="w-5 h-5 text-amber-600 shrink-0 mt-0.5" />
              <div>
                <strong className="block font-bold mb-0.5">
                  {t(
                    'Documented High-Risk Cross-Interaction Alert',
                    'Alerte d’Interaction Médicamenteuse Documentée',
                    'تنبيه تفاعل دوائي خطير موثق'
                  )}
                </strong>
                <span>{comparison.interaction_alert}</span>
              </div>
            </div>
          )}

          {/* Side-by-Side Comparison Matrix */}
          <div className="rounded-3xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 overflow-hidden shadow-sm">
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-start">
                <thead>
                  <tr className="bg-slate-50 dark:bg-slate-950 border-b border-slate-200 dark:border-slate-800">
                    <th className="py-3.5 px-4 font-bold text-slate-600 dark:text-slate-300 w-48 text-start">
                      {t('Clinical Dimension', 'Critère Clinique', 'المحور السريري')}
                    </th>
                    {Object.keys(comparison.matrix[0]?.values || {}).map((medHeader) => (
                      <th
                        key={medHeader}
                        className="py-3.5 px-4 font-extrabold text-sky-700 dark:text-teal-300 text-start min-w-[240px]"
                      >
                        {medHeader}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {comparison.matrix.map((row, idx) => (
                    <tr key={idx} className="align-top hover:bg-slate-50/50 dark:hover:bg-slate-800/30">
                      <td className="py-3.5 px-4 font-bold text-slate-800 dark:text-slate-200 bg-slate-50/40 dark:bg-slate-950/30">
                        {row.dimension}
                      </td>
                      {Object.entries(row.values).map(([medKey, val]) => (
                        <td
                          key={medKey}
                          className="py-3.5 px-4 text-slate-600 dark:text-slate-300 leading-relaxed"
                        >
                          {val}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* Grounded AI Synthesis & Citations */}
          <div className="rounded-3xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-6 shadow-sm space-y-4">
            <MarkdownRenderer content={comparison.ai_clinical_synthesis} />
            <CitationList citations={comparison.citations} />
          </div>
        </div>
      )}
    </div>
  );
};
