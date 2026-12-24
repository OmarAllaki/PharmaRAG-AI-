import React, { useEffect, useMemo, useState } from 'react';
import { AlertCircle, AlertTriangle, Check, GitCompare, Loader2, Search, Trash2 } from 'lucide-react';
import { CitationDrawer } from '../components/CitationDrawer';
import { MarkdownRenderer } from '../components/MarkdownRenderer';
import { MedicationPhoto } from '../components/MedicationPhoto';
import { useApp } from '../context/AppContext';
import { apiClient } from '../services/api';
import type { Medication, MedicationCompareResponse } from '../types';
import { formatSimpleGenericName, normalizeClinicalText } from '../utils/clinicalDomains';

function isMissingCellValue(val?: string): boolean {
  if (!val || !val.trim()) return true;
  const n = val.trim().toLowerCase();
  return (
    n === '—' ||
    n === '-' ||
    n === 'n/a' ||
    n.includes('not specified') ||
    n.includes('not available') ||
    n.includes('non spécifié') ||
    n.includes('missing')
  );
}

export const MedicationComparePage: React.FC = () => {
  const { compareIds, toggleCompareMedication, clearCompare, language, t } = useApp();

  const [allMeds, setAllMeds] = useState<Medication[]>([]);
  const [pickerSearch, setPickerSearch] = useState<string>('');
  const [comparison, setComparison] = useState<MedicationCompareResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiClient
      .getMedicines({ limit: 300 })
      .then(setAllMeds)
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load medicines'));
  }, []);

  useEffect(() => {
    if (compareIds.length === 2) {
      setError(null);
      setLoading(true);
      apiClient
        .compareMedications(compareIds, language)
        .then(setComparison)
        .catch((err) => setError(err instanceof Error ? err.message : 'Comparison failed'))
        .finally(() => setLoading(false));
    } else {
      setComparison(null);
    }
  }, [compareIds, language]);

  const selectedMeds = useMemo(
    () => allMeds.filter((m) => compareIds.includes(m.id)),
    [allMeds, compareIds]
  );

  const filteredPicker = useMemo(() => {
    const q = normalizeClinicalText(pickerSearch.trim());
    if (!q) return allMeds.slice(0, 60);
    return allMeds
      .filter((m) => normalizeClinicalText(`${m.brand_name} ${m.generic_name}`).includes(q))
      .slice(0, 60);
  }, [allMeds, pickerSearch]);

  return (
    <div className="space-y-5">
      <section className="rounded-lg bg-white dark:bg-[#121215] border border-zinc-200 dark:border-zinc-800 p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-xl font-bold text-zinc-900 dark:text-zinc-100">
              {t('Compare 2 OpenFDA Medicines', 'Comparer 2 Médicaments OpenFDA', 'مقارنة دواءين من OpenFDA')}
            </h1>
            <p className="text-xs text-zinc-500 mt-0.5">
              {t(
                'Side-by-side comparison with automatic missing-field and interaction uncertainty alerts.',
                'Comparaison côte à côte avec signalement des sections absentes du label US FDA.',
                'مقارنة جنباً إلى جنب مع تنبيهات التفاعلات والحقول غير الموثقة.'
              )}
            </p>
          </div>

          {compareIds.length > 0 && (
            <button
              type="button"
              onClick={clearCompare}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md border border-zinc-200 dark:border-zinc-800 text-xs font-semibold hover:text-red-600"
            >
              <Trash2 className="w-3.5 h-3.5" />
              <span>{t('Reset', 'Réinitialiser', 'مسح')}</span>
            </button>
          )}
        </div>

        <div className="relative max-w-sm">
          <Search className="w-3.5 h-3.5 text-zinc-400 absolute start-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={pickerSearch}
            onChange={(e) => setPickerSearch(e.target.value)}
            placeholder={t('Filter medicines...', 'Filtrer les médicaments...', 'تصفية الأدوية...')}
            className="w-full ps-8 pe-3 py-1.5 rounded-md border border-zinc-200 dark:border-zinc-800 bg-[#FAFAFA] dark:bg-[#09090B] text-xs focus:outline-none focus:border-teal-600"
          />
        </div>

        <div className="max-h-40 overflow-y-auto p-2 rounded-md border border-zinc-200 dark:border-zinc-800 bg-[#FAFAFA] dark:bg-[#09090B] flex flex-wrap gap-1.5">
          {filteredPicker.map((med) => {
            const selected = compareIds.includes(med.id);
            return (
              <button
                key={med.id}
                type="button"
                onClick={() => toggleCompareMedication(med.id)}
                className={`inline-flex items-center gap-1 px-2.5 py-1 rounded text-xs font-medium border transition-colors ${
                  selected
                    ? 'bg-teal-600 text-white border-teal-600'
                    : 'bg-white dark:bg-[#121215] border-zinc-200 dark:border-zinc-800 hover:border-teal-600'
                }`}
              >
                {selected && <Check className="w-3 h-3" />}
                <span>{med.brand_name}</span>
              </button>
            );
          })}
        </div>

        {error && (
          <div className="rounded-md bg-red-50 border border-red-200 p-3 text-xs text-red-700">
            {error}
          </div>
        )}
      </section>

      {loading && (
        <div className="py-16 flex items-center justify-center gap-2 text-xs text-zinc-500">
          <Loader2 className="w-4 h-4 animate-spin text-teal-600" />
          <span>{t('Comparing OpenFDA labels...', 'Comparaison en cours...', 'جاري المقارنة...')}</span>
        </div>
      )}

      {!loading && compareIds.length < 2 && (
        <div className="rounded-lg bg-white dark:bg-[#121215] border border-zinc-200 dark:border-zinc-800 p-12 text-center space-y-2">
          <GitCompare className="w-6 h-6 mx-auto text-zinc-400" />
          <p className="text-xs text-zinc-500">
            {t(
              `Select 2 medicines above (${compareIds.length}/2)`,
              `Sélectionnez 2 médicaments ci-dessus (${compareIds.length}/2)`,
              `اختر دواءين أعلاه (${compareIds.length}/2)`
            )}
          </p>
        </div>
      )}

      {comparison && !loading && (
        <div className="space-y-4">
          {selectedMeds.length === 2 && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              {selectedMeds.map((med) => (
                <div
                  key={med.id}
                  className="rounded-lg bg-white dark:bg-[#121215] border border-zinc-200 dark:border-zinc-800 p-3 flex items-center gap-3"
                >
                  <div className="w-14 h-14 rounded overflow-hidden shrink-0 border border-zinc-200 dark:border-zinc-800">
                    <MedicationPhoto
                      medication={med}
                      className="w-full h-full object-cover bg-zinc-50"
                    />
                  </div>
                  <div className="min-w-0">
                    <p className="font-bold text-sm text-zinc-900 dark:text-zinc-100 truncate">
                      {med.brand_name}
                    </p>
                    <p className="text-xs text-teal-700 dark:text-teal-400 truncate">
                      {formatSimpleGenericName(med)}
                    </p>
                  </div>
                </div>
              ))}
            </div>
          )}

          {comparison.interaction_alert && (
            <div className="rounded-md bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800 p-3.5 flex items-start gap-2.5 text-xs text-amber-900 dark:text-amber-200">
              <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
              <span>{comparison.interaction_alert}</span>
            </div>
          )}

          <div className="rounded-lg bg-white dark:bg-[#121215] border border-zinc-200 dark:border-zinc-800 overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-start">
                <thead>
                  <tr className="bg-[#FAFAFA] dark:bg-[#09090B] border-b border-zinc-200 dark:border-zinc-800">
                    <th className="py-3 px-4 font-bold text-zinc-700 dark:text-zinc-300 w-44 text-start">
                      {t('Section', 'Rubrique', 'القسم')}
                    </th>
                    {Object.keys(comparison.matrix[0]?.values || {}).map((h) => (
                      <th
                        key={h}
                        className="py-3 px-4 font-bold text-teal-700 dark:text-teal-400 text-start min-w-[240px]"
                      >
                        {h}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-zinc-100 dark:divide-zinc-800">
                  {comparison.matrix.map((row, idx) => (
                    <tr key={idx} className="align-top">
                      <td className="py-3 px-4 font-semibold text-zinc-900 dark:text-zinc-100 bg-[#FAFAFA]/60 dark:bg-[#09090B]/60">
                        {row.dimension}
                      </td>
                      {Object.entries(row.values).map(([k, val]) => {
                        const missing = isMissingCellValue(val);
                        return (
                          <td
                            key={k}
                            className={`py-3 px-4 leading-relaxed ${
                              missing
                                ? 'bg-amber-50/40 dark:bg-amber-950/15'
                                : 'text-zinc-600 dark:text-zinc-300'
                            }`}
                          >
                            {missing ? (
                              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-amber-100/70 dark:bg-amber-900/40 text-amber-800 dark:text-amber-300 text-[11px]">
                                <AlertCircle className="w-3 h-3" />
                                {t('Not in US FDA label', 'Absent du label FDA', 'غير مذكور في النشرة')}
                              </span>
                            ) : (
                              <div className="max-h-40 overflow-y-auto pe-1">{val}</div>
                            )}
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="rounded-lg bg-white dark:bg-[#121215] border border-zinc-200 dark:border-zinc-800 p-5 space-y-3">
            <MarkdownRenderer content={comparison.ai_clinical_synthesis} />
            <CitationDrawer citations={comparison.citations} />
          </div>
        </div>
      )}
    </div>
  );
};
