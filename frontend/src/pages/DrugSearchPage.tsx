import React, { useEffect, useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { MedicationPhoto } from '../components/MedicationPhoto';
import { apiClient } from '../services/api';
import type { Medication } from '../types';
import {
  cleanPlainClinicalText,
  formatSimpleGenericName,
  FRENCH_CATEGORIES,
  getFrenchCategoryLabel,
  matchesFrenchCategory,
  normalizeClinicalText,
} from '../utils/clinicalDomains';

export const DrugSearchPage: React.FC = () => {
  const [searchParams] = useSearchParams();

  const [medications, setMedications] = useState<Medication[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const [searchQuery, setSearchQuery] = useState<string>(searchParams.get('q') || '');
  const [selectedCategory, setSelectedCategory] = useState<string>('ALL');

  useEffect(() => {
    const qParam = searchParams.get('q');
    if (qParam !== null) setSearchQuery(qParam);
  }, [searchParams]);

  useEffect(() => {
    setLoading(true);
    apiClient
      .getMedicines({ limit: 300 })
      .then((data) => setMedications(data))
      .catch(() => setError('Impossible de charger la liste des médicaments pour le moment.'))
      .finally(() => setLoading(false));
  }, []);

  const filteredMedications = useMemo(() => {
    const q = normalizeClinicalText(searchQuery.trim());
    return medications.filter((med) => {
      if (!matchesFrenchCategory(med, selectedCategory)) {
        return false;
      }
      if (q) {
        const haystack = normalizeClinicalText(
          `${med.brand_name} ${med.generic_name} ${med.therapeutic_class} ${med.purpose || ''} ${(
            med.active_ingredients || []
          ).join(' ')} ${med.indications}`
        );
        if (!haystack.includes(q)) return false;
      }
      return true;
    });
  }, [medications, searchQuery, selectedCategory]);

  return (
    <div className="max-w-4xl mx-auto px-5 py-8 space-y-6">
      {/* Simple Human Header */}
      <div className="space-y-1.5">
        <h1 className="text-2xl font-semibold text-neutral-900 tracking-tight">
          Rechercher un médicament
        </h1>
        <p className="text-sm text-neutral-600">
          Consultez les notices simplifiées ou posez une question sur l’utilisation, la posologie
          et les précautions d’un médicament.
        </p>
      </div>

      {/* Search Bar & Category Tabs */}
      <div className="space-y-3">
        <div className="relative">
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Rechercher par nom (ex : Doliprane, Augmentin, Spasfon, Ventoline) ou par symptôme..."
            className="w-full px-4 py-2.5 rounded-md border border-neutral-300 bg-white text-sm text-neutral-900 placeholder:text-neutral-400 focus:outline-none focus:border-neutral-900 transition-colors"
          />
          {searchQuery && (
            <button
              type="button"
              onClick={() => setSearchQuery('')}
              className="absolute right-3 top-1/2 -translate-y-1/2 text-xs text-neutral-500 hover:text-neutral-900"
            >
              Effacer
            </button>
          )}
        </div>

        <div className="flex flex-wrap gap-1.5">
          {FRENCH_CATEGORIES.map((cat) => {
            const active = selectedCategory === cat.id;
            return (
              <button
                key={cat.id}
                type="button"
                onClick={() => setSelectedCategory(cat.id)}
                className={`px-3 py-1.5 rounded text-xs font-medium border transition-colors ${
                  active
                    ? 'bg-neutral-900 text-white border-neutral-900'
                    : 'bg-white text-neutral-600 border-neutral-300 hover:border-neutral-500 hover:text-neutral-900'
                }`}
              >
                {cat.label}
              </button>
            );
          })}
        </div>
      </div>

      {error && (
        <div className="rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
          {error}
        </div>
      )}

      {/* Results Count & Clean 2-Column List */}
      {loading ? (
        <p className="py-12 text-sm text-neutral-500">Chargement des notices...</p>
      ) : filteredMedications.length === 0 ? (
        <div className="rounded-md bg-white border border-neutral-200 p-8 text-center space-y-2">
          <p className="text-sm font-medium text-neutral-800">
            Aucun médicament ne correspond à votre recherche.
          </p>
          <button
            type="button"
            onClick={() => {
              setSearchQuery('');
              setSelectedCategory('ALL');
            }}
            className="text-xs font-medium text-neutral-600 underline underline-offset-4 hover:text-neutral-900"
          >
            Réinitialiser la recherche
          </button>
        </div>
      ) : (
        <div className="space-y-3">
          <p className="text-xs text-neutral-500">
            {filteredMedications.length}{' '}
            {filteredMedications.length > 1 ? 'médicaments affichés' : 'médicament affiché'}
          </p>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
            {filteredMedications.map((med) => {
              const summary =
                (med.purpose && med.purpose.trim()) || cleanPlainClinicalText(med.indications);

              return (
                <Link
                  key={med.id}
                  to={`/medicines/${med.id}`}
                  className="bg-white border border-neutral-200 rounded-md p-4 hover:border-neutral-400 transition-colors flex gap-4 items-start"
                >
                  <MedicationPhoto
                    medication={med}
                    className="w-20 h-20 rounded object-cover shrink-0 border border-neutral-100"
                  />

                  <div className="min-w-0 flex-1 space-y-1">
                    <div className="flex items-baseline justify-between gap-2">
                      <h2 className="font-semibold text-base text-neutral-900 truncate">
                        {med.brand_name}
                      </h2>
                      <span className="text-[11px] text-neutral-500 shrink-0">
                        {getFrenchCategoryLabel(med)}
                      </span>
                    </div>

                    <p className="text-xs text-neutral-500 truncate">
                      {formatSimpleGenericName(med)}
                    </p>

                    <p className="text-xs text-neutral-700 line-clamp-2 leading-relaxed pt-0.5">
                      {summary}
                    </p>
                  </div>
                </Link>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
};
