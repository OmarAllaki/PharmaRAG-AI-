import React, { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import {
  Check,
  ExternalLink,
  FileText,
  GitCompare,
  Loader2,
  MessageSquare,
  Plus,
  Search,
  X,
} from 'lucide-react';
import { MedicationPhoto } from '../components/MedicationPhoto';
import { useApp } from '../context/AppContext';
import { apiClient } from '../services/api';
import type { Medication, UnifiedSearchChunkHit } from '../types';
import {
  cleanPlainClinicalText,
  formatActiveIngredients,
  formatSimpleGenericName,
  getCategoryLabel,
  getMedicationCategory,
  matchesSimpleCategory,
  normalizeClinicalText,
  SIMPLE_CATEGORIES,
} from '../utils/clinicalDomains';

export const DrugSearchPage: React.FC = () => {
  const { language, compareIds, toggleCompareMedication, addRecentSearch, t } = useApp();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();

  const [medications, setMedications] = useState<Medication[]>([]);
  const [chunkHits, setChunkHits] = useState<UnifiedSearchChunkHit[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [searchingChunks, setSearchingChunks] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const [searchQuery, setSearchQuery] = useState<string>(searchParams.get('q') || '');
  const [selectedCategory, setSelectedCategory] = useState<string>('ALL');
  const [visibleCount, setVisibleCount] = useState<number>(36);

  useEffect(() => {
    const qParam = searchParams.get('q');
    if (qParam !== null) {
      setSearchQuery(qParam);
    }
  }, [searchParams]);

  useEffect(() => {
    setLoading(true);
    apiClient
      .getMedicines({ limit: 300 })
      .then((data) => {
        setMedications(data);
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load medicines'))
      .finally(() => setLoading(false));
  }, []);

  // Debounced unified search (/api/search) + record recent search when user types >= 3 chars
  useEffect(() => {
    const trimmed = searchQuery.trim();
    setVisibleCount(36);
    if (trimmed.length < 3) {
      setChunkHits([]);
      return;
    }
    const timer = setTimeout(() => {
      addRecentSearch(trimmed);
      setSearchingChunks(true);
      apiClient
        .unifiedSearch({ q: trimmed, kb_type: 'openfda', limit: 6 })
        .then((res) => {
          setChunkHits(res.chunks || []);
        })
        .catch(() => {
          setChunkHits([]);
        })
        .finally(() => setSearchingChunks(false));
    }, 350);
    return () => clearTimeout(timer);
  }, [searchQuery]);

  const filteredMedications = useMemo(() => {
    const q = normalizeClinicalText(searchQuery.trim());
    return medications.filter((med) => {
      if (!matchesSimpleCategory(med, selectedCategory)) {
        return false;
      }
      if (q) {
        const haystack = normalizeClinicalText(
          `${med.brand_name} ${med.generic_name} ${med.therapeutic_class} ${med.purpose || ''} ${(
            med.active_ingredients || []
          ).join(' ')} ${med.indications} ${med.openfda_set_id || ''}`
        );
        if (!haystack.includes(q)) return false;
      }
      return true;
    });
  }, [medications, searchQuery, selectedCategory]);

  const displayedMedications = useMemo(
    () => filteredMedications.slice(0, visibleCount),
    [filteredMedications, visibleCount]
  );

  return (
    <div className="space-y-5">
      {/* Search Header */}
      <section className="rounded-lg bg-white dark:bg-[#121215] border border-zinc-200 dark:border-zinc-800 p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <span className="font-mono text-[10px] font-semibold uppercase tracking-widest text-teal-600 dark:text-teal-400">
              {t('OPENFDA MEDICINE DIRECTORY', 'RÉPERTOIRE MÉDICAMENTS OPENFDA', 'دليل أدوية OpenFDA')}
            </span>
            <div className="flex items-center gap-2.5 mt-0.5">
              <h1 className="text-xl sm:text-2xl font-bold text-zinc-900 dark:text-zinc-100">
                {t('Medicine Search', 'Recherche de Médicaments', 'البحث عن الأدوية')}
              </h1>
              {!loading && (
                <span className="px-2 py-0.5 rounded font-mono text-xs font-semibold bg-zinc-100 text-zinc-700 dark:bg-zinc-800 dark:text-zinc-300 tabular-nums">
                  {filteredMedications.length} / {medications.length}
                </span>
              )}
            </div>
          </div>

          {compareIds.length === 2 && (
            <button
              type="button"
              onClick={() => navigate('/compare')}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-md bg-teal-600 hover:bg-teal-700 text-white text-xs font-semibold transition-colors"
            >
              <GitCompare className="w-3.5 h-3.5" />
              <span>{t('Compare Selected (2)', 'Comparer (2)', 'مقارنة (2)')}</span>
            </button>
          )}
        </div>

        {/* Fast Search Input */}
        <div className="relative">
          <Search className="w-4 h-4 text-zinc-400 absolute start-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder={t(
              'Search by Brand Name, Generic Name, Active Ingredient, Purpose, or Set ID...',
              'Rechercher par Nom commercial, DCI / Générique, Principe actif, Rôle ou Set ID...',
              'ابحث بالاسم التجاري أو العلمي أو المادة الفعالة...'
            )}
            className="w-full ps-10 pe-10 py-2.5 rounded-md border border-zinc-200 dark:border-zinc-800 bg-[#FAFAFA] dark:bg-[#09090B] text-sm focus:outline-none focus:border-teal-600"
          />
          {searchQuery && (
            <button
              type="button"
              onClick={() => setSearchQuery('')}
              className="absolute end-3 top-1/2 -translate-y-1/2 text-zinc-400 hover:text-zinc-700"
            >
              <X className="w-4 h-4" />
            </button>
          )}
        </div>

        {/* Category Filter Pills */}
        <div className="flex flex-wrap gap-1.5">
          {SIMPLE_CATEGORIES.map((cat) => {
            const active = selectedCategory === cat.id;
            return (
              <button
                key={cat.id}
                type="button"
                onClick={() => {
                  setSelectedCategory(cat.id);
                  setVisibleCount(36);
                }}
                className={`px-3 py-1 rounded-md text-xs font-medium border transition-colors ${
                  active
                    ? 'bg-zinc-900 text-white border-zinc-900 dark:bg-teal-600 dark:border-teal-600'
                    : 'bg-white dark:bg-[#09090B] border-zinc-200 dark:border-zinc-800 text-zinc-600 dark:text-zinc-400 hover:border-teal-600'
                }`}
              >
                {getCategoryLabel(cat, language)}
              </button>
            );
          })}
        </div>
      </section>

      {/* Top Hybrid Passage Matches from GET /api/search when searching */}
      {searchQuery.trim().length >= 3 && (chunkHits.length > 0 || searchingChunks) && (
        <section className="rounded-lg bg-white dark:bg-[#121215] border border-zinc-200 dark:border-zinc-800 p-4 space-y-2.5">
          <div className="flex items-center justify-between text-xs">
            <span className="font-mono text-[10px] font-semibold uppercase tracking-wider text-teal-600 dark:text-teal-400">
              {t(
                'TOP HYBRID PASSAGE MATCHES (/api/search)',
                'EXTRAITS PERTINENTS RETROUVÉS (/api/search)',
                'أبرز المقتطفات المطابقة (/api/search)'
              )}
            </span>
            {searchingChunks && <Loader2 className="w-3.5 h-3.5 animate-spin text-teal-600" />}
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
            {chunkHits.slice(0, 4).map((hit, idx) => (
              <div
                key={`${hit.chunk_id}-${idx}`}
                className="rounded border border-zinc-200 dark:border-zinc-800 bg-[#FAFAFA] dark:bg-[#09090B] p-2.5 text-xs space-y-1"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-zinc-900 dark:text-zinc-100 truncate">
                    {hit.document_title}
                  </span>
                  <span className="px-1.5 py-0.2 rounded font-mono text-[10px] bg-teal-50 text-teal-800 dark:bg-teal-950 dark:text-teal-300 shrink-0">
                    {hit.section_title}
                  </span>
                </div>
                <p className="text-[11px] text-zinc-600 dark:text-zinc-400 line-clamp-2">
                  “{hit.excerpt}”
                </p>
              </div>
            ))}
          </div>
        </section>
      )}

      {error && (
        <div className="rounded-md bg-red-50 border border-red-200 p-3.5 text-xs text-red-700">
          {error}
        </div>
      )}

      {loading ? (
        <div className="py-20 flex items-center justify-center gap-2 text-xs text-zinc-500">
          <Loader2 className="w-4 h-4 animate-spin text-teal-600" />
          <span>{t('Loading OpenFDA medicines...', 'Chargement des médicaments OpenFDA...', 'جاري التحميل...')}</span>
        </div>
      ) : filteredMedications.length === 0 ? (
        <div className="rounded-lg bg-white dark:bg-[#121215] border border-zinc-200 dark:border-zinc-800 p-12 text-center space-y-2">
          <p className="font-bold text-sm text-zinc-900 dark:text-zinc-100">
            {t('No matching medicine found', 'Aucun médicament trouvé', 'لم يتم العثور على دواء مطابق')}
          </p>
          <p className="text-xs text-zinc-500">
            {t(
              'Try another keyword or sync additional records from OpenFDA in Settings.',
              'Essayez un autre terme ou synchronisez de nouvelles notices OpenFDA dans Paramètres.',
              'جرب كلمة أخرى أو قم بمزامنة أدوية إضافية من الإعدادات.'
            )}
          </p>
        </div>
      ) : (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
            {displayedMedications.map((med) => {
              const category = getMedicationCategory(med);
              const inCompare = compareIds.includes(med.id);
              const genericClean = formatSimpleGenericName(med);
              const ingredientsClean = formatActiveIngredients(med.active_ingredients);
              const setId = med.product_identifiers?.set_id || med.openfda_set_id;
              const dailyMedUrl =
                med.product_identifiers?.dailymed_url ||
                (med.source_url && med.source_url.startsWith('http') ? med.source_url : null) ||
                (setId ? `https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=${setId}` : null);
              const summaryText =
                (med.purpose && med.purpose.trim()) || cleanPlainClinicalText(med.indications);

              return (
                <article
                  key={med.id}
                  className="rounded-lg bg-white dark:bg-[#121215] border border-zinc-200 dark:border-zinc-800 hover:border-teal-600 dark:hover:border-teal-500 overflow-hidden flex flex-col justify-between transition-colors"
                >
                  <div>
                    <Link
                      to={`/medicines/${med.id}`}
                      className="block border-b border-zinc-100 dark:border-zinc-800"
                    >
                      <MedicationPhoto
                        medication={med}
                        className="h-36 w-full object-cover bg-zinc-50"
                      />
                    </Link>

                    <div className="p-4 space-y-2">
                      <div className="flex items-center justify-between gap-2">
                        <span
                          className={`px-2 py-0.5 rounded text-[10px] font-semibold border ${category.badgeClass}`}
                        >
                          {getCategoryLabel(category, language)}
                        </span>

                        <button
                          type="button"
                          onClick={() => toggleCompareMedication(med.id)}
                          className={`inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-semibold border transition-colors ${
                            inCompare
                              ? 'bg-teal-600 text-white border-teal-600'
                              : 'border-zinc-200 dark:border-zinc-700 text-zinc-500 hover:border-teal-600'
                          }`}
                        >
                          {inCompare ? <Check className="w-3 h-3" /> : <Plus className="w-3 h-3" />}
                          <span>{t('Compare', 'Comparer', 'قارن')}</span>
                        </button>
                      </div>

                      <div>
                        <Link
                          to={`/medicines/${med.id}`}
                          className="block font-bold text-sm text-zinc-900 dark:text-zinc-100 hover:text-teal-600 dark:hover:text-teal-400 truncate"
                        >
                          {med.brand_name}
                        </Link>
                        <p className="text-xs font-medium text-teal-700 dark:text-teal-400 truncate">
                          {genericClean}
                        </p>
                        {ingredientsClean && ingredientsClean !== genericClean && (
                          <p className="text-[11px] text-zinc-500 truncate mt-0.5">
                            {ingredientsClean}
                          </p>
                        )}
                      </div>

                      {setId && (
                        <div className="flex items-center justify-between gap-1 font-mono text-[10px] text-zinc-400 bg-[#FAFAFA] dark:bg-[#09090B] px-2 py-1 rounded border border-zinc-100 dark:border-zinc-800">
                          <span className="truncate" title={String(setId)}>
                            SetID: {String(setId).slice(0, 12)}…
                          </span>
                          {dailyMedUrl && (
                            <a
                              href={String(dailyMedUrl)}
                              target="_blank"
                              rel="noreferrer"
                              className="text-teal-600 hover:underline shrink-0"
                              title="Official DailyMed Label"
                            >
                              <ExternalLink className="w-3 h-3" />
                            </a>
                          )}
                        </div>
                      )}

                      <p className="text-xs text-zinc-600 dark:text-zinc-400 line-clamp-2 leading-relaxed">
                        {summaryText}
                      </p>
                    </div>
                  </div>

                  <div className="px-4 pb-4 pt-1 flex items-center gap-2">
                    <Link
                      to={`/medicines/${med.id}`}
                      className="flex-1 inline-flex items-center justify-center gap-1.5 py-1.5 rounded-md bg-zinc-900 hover:bg-zinc-800 dark:bg-teal-600 dark:hover:bg-teal-500 text-white text-xs font-semibold transition-colors"
                    >
                      <FileText className="w-3.5 h-3.5" />
                      <span>{t('Monograph', 'Notice FDA', 'النشرة')}</span>
                    </Link>

                    <Link
                      to={`/chat?med=${med.id}&kb=openfda&q=${encodeURIComponent(
                        t(
                          `What are the indications, dosage, and warnings for ${med.brand_name}?`,
                          `Quelles sont les indications, la posologie et les précautions de ${med.brand_name} ?`,
                          `ما هي دواعي الاستعمال والتحذيرات لدواء ${med.brand_name}؟`
                        )
                      )}&autostart=1`}
                      className="inline-flex items-center justify-center gap-1 px-2.5 py-1.5 rounded-md border border-zinc-200 dark:border-zinc-800 hover:border-teal-600 text-xs font-semibold transition-colors"
                    >
                      <MessageSquare className="w-3.5 h-3.5 text-teal-600" />
                      <span>Chat</span>
                    </Link>
                  </div>
                </article>
              );
            })}
          </div>

          {filteredMedications.length > visibleCount && (
            <div className="pt-2 text-center">
              <button
                type="button"
                onClick={() => setVisibleCount((prev) => prev + 36)}
                className="px-5 py-2 rounded-md border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-[#121215] hover:border-teal-600 text-xs font-semibold"
              >
                {t(
                  `Load More Medicines (${filteredMedications.length - visibleCount} remaining)`,
                  `Afficher plus de médicaments (${filteredMedications.length - visibleCount} restants)`,
                  `عرض المزيد (${filteredMedications.length - visibleCount})`
                )}
              </button>
            </div>
          )}
        </>
      )}
    </div>
  );
};
