import React, { useEffect, useState } from 'react';
import { useApp } from '../context/AppContext';
import { apiClient } from '../services/api';
import type { Medication, MedicationCompareResponse } from '../types';
import { cleanPlainClinicalText, formatSimpleGenericName } from '../utils/clinicalDomains';

export const MedicationComparePage: React.FC = () => {
  const { compareIds, setComparePair } = useApp();

  const [allMeds, setAllMeds] = useState<Medication[]>([]);
  const [firstId, setFirstId] = useState<string>(compareIds[0] || '');
  const [secondId, setSecondId] = useState<string>(compareIds[1] || '');

  const [comparison, setComparison] = useState<MedicationCompareResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiClient
      .getMedicines({ limit: 300 })
      .then((meds) => {
        setAllMeds(meds);
        if (!firstId && meds.length >= 2) {
          setFirstId(meds[0].id);
          setSecondId(meds[1].id);
          setComparePair(meds[0].id, meds[1].id);
        }
      })
      .catch(() => setError('Impossible de charger la liste des médicaments.'));
  }, []);

  useEffect(() => {
    if (firstId && secondId && firstId !== secondId) {
      setError(null);
      setLoading(true);
      setComparePair(firstId, secondId);
      apiClient
        .compareMedications([firstId, secondId], 'fr')
        .then(setComparison)
        .catch(() => setError('Impossible de comparer ces deux médicaments.'))
        .finally(() => setLoading(false));
    } else {
      setComparison(null);
    }
  }, [firstId, secondId]);

  const firstMed = allMeds.find((m) => m.id === firstId);
  const secondMed = allMeds.find((m) => m.id === secondId);

  const rows =
    firstMed && secondMed
      ? [
          {
            label: 'Principe actif',
            a: formatSimpleGenericName(firstMed),
            b: formatSimpleGenericName(secondMed),
          },
          {
            label: 'À quoi ça sert',
            a: (firstMed.purpose && firstMed.purpose.trim()) || cleanPlainClinicalText(firstMed.indications),
            b: (secondMed.purpose && secondMed.purpose.trim()) || cleanPlainClinicalText(secondMed.indications),
          },
          {
            label: 'Posologie habituelle',
            a: firstMed.posology,
            b: secondMed.posology,
          },
          {
            label: 'Contre-indications',
            a: firstMed.contraindications,
            b: secondMed.contraindications,
          },
          {
            label: 'Précautions et interactions',
            a: [firstMed.warnings_precautions, firstMed.interactions].filter(Boolean).join('\n\n'),
            b: [secondMed.warnings_precautions, secondMed.interactions].filter(Boolean).join('\n\n'),
          },
          {
            label: 'Effets indésirables',
            a: firstMed.side_effects,
            b: secondMed.side_effects,
          },
        ]
      : [];

  return (
    <div className="max-w-4xl mx-auto px-5 py-8 space-y-6">
      <div className="space-y-1.5">
        <h1 className="text-2xl font-semibold text-neutral-900 tracking-tight">
          Comparer deux médicaments
        </h1>
        <p className="text-sm text-neutral-600">
          Sélectionnez deux médicaments pour comparer simplement leur rôle, leur posologie et leurs
          précautions.
        </p>
      </div>

      {/* Simple 2-Dropdown Selector */}
      <div className="bg-white border border-neutral-200 rounded-md p-5 grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div>
          <label className="block text-xs font-medium text-neutral-600 mb-1.5">
            Choisir un premier médicament
          </label>
          <select
            value={firstId}
            onChange={(e) => setFirstId(e.target.value)}
            className="w-full px-3 py-2 rounded border border-neutral-300 bg-white text-sm text-neutral-900 focus:outline-none focus:border-neutral-900"
          >
            <option value="">Sélectionner...</option>
            {allMeds.map((m) => (
              <option key={m.id} value={m.id}>
                {m.brand_name} ({formatSimpleGenericName(m)})
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-xs font-medium text-neutral-600 mb-1.5">
            Choisir un second médicament
          </label>
          <select
            value={secondId}
            onChange={(e) => setSecondId(e.target.value)}
            className="w-full px-3 py-2 rounded border border-neutral-300 bg-white text-sm text-neutral-900 focus:outline-none focus:border-neutral-900"
          >
            <option value="">Sélectionner...</option>
            {allMeds.map((m) => (
              <option key={m.id} value={m.id}>
                {m.brand_name} ({formatSimpleGenericName(m)})
              </option>
            ))}
          </select>
        </div>
      </div>

      {firstId && secondId && firstId === secondId && (
        <p className="text-xs text-neutral-500">
          Veuillez choisir deux médicaments différents pour afficher le comparatif.
        </p>
      )}

      {error && (
        <div className="rounded-md border border-red-200 bg-red-50 px-4 py-3 text-xs text-red-800">
          {error}
        </div>
      )}

      {loading && <p className="text-sm text-neutral-500">Comparaison en cours...</p>}

      {comparison?.interaction_alert && !loading && (
        <div className="rounded-md border border-amber-200 bg-amber-50/70 px-4 py-3 text-xs text-amber-900 leading-relaxed">
          <strong className="font-semibold">Point d’attention : </strong>
          {comparison.interaction_alert}
        </div>
      )}

      {/* Clean 2-Column French Comparison Table */}
      {firstMed && secondMed && firstId !== secondId && (
        <div className="bg-white border border-neutral-200 rounded-md overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left border-collapse">
              <thead>
                <tr className="border-b border-neutral-200 bg-[#FAF9F6]">
                  <th className="py-3.5 px-4 font-medium text-neutral-500 w-44">Rubrique</th>
                  <th className="py-3.5 px-4 font-semibold text-neutral-900 min-w-[240px]">
                    {firstMed.brand_name}
                  </th>
                  <th className="py-3.5 px-4 font-semibold text-neutral-900 min-w-[240px]">
                    {secondMed.brand_name}
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-neutral-200 text-xs sm:text-sm">
                {rows.map((row, idx) => (
                  <tr key={idx} className="align-top">
                    <td className="py-4 px-4 font-medium text-neutral-700 bg-[#FAF9F6]/60">
                      {row.label}
                    </td>
                    <td className="py-4 px-4 text-neutral-700 leading-relaxed whitespace-pre-line">
                      {row.a && row.a.trim() ? row.a : 'Non précisé dans la notice.'}
                    </td>
                    <td className="py-4 px-4 text-neutral-700 leading-relaxed whitespace-pre-line">
                      {row.b && row.b.trim() ? row.b : 'Non précisé dans la notice.'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};
