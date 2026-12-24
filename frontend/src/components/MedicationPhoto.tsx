import React, { useEffect, useMemo, useState } from 'react';
import { Pill } from 'lucide-react';
import type { Medication } from '../types';
import { normalizeClinicalText, slugifyBrandName } from '../utils/clinicalDomains';

let cachedIndexMap: Record<string, string> | null = null;
let pendingIndexFetch: Promise<Record<string, string>> | null = null;

const PHOTO_SYNONYM_SLUGS: Record<string, string> = {
  acetaminophen: 'doliprane',
  tylenol: 'doliprane',
  paracetamol: 'doliprane',
  ibuprofen: 'advil',
  diclofenac: 'voltarene',
  amoxicillin: 'clamoxyl',
  amoxil: 'clamoxyl',
  'amoxicillin-and-clavulanate-potassium': 'augmentin',
  azithromycin: 'zithromax',
  omeprazole: 'mopral',
  prilosec: 'mopral',
  esomeprazole: 'mopral',
  nexium: 'mopral',
  loperamide: 'imodium',
  metformin: 'glucophage',
  albuterol: 'ventoline',
  salbutamol: 'ventoline',
  ventolin: 'ventoline',
  'ventolin-hfa': 'ventoline',
  cetirizine: 'zyrtec',
  desloratadine: 'aerius',
  loratadine: 'zyrtec',
  claritin: 'zyrtec',
  prednisone: 'solupred',
  prednisolone: 'solupred',
  aspirin: 'kardegic',
  'bayer-aspirin': 'kardegic',
  'low-dose-aspirin': 'kardegic',
  atorvastatin: 'tahor',
  lipitor: 'tahor',
  amlodipine: 'amlor',
  norvasc: 'amlor',
  levothyroxine: 'levothyrox',
  synthroid: 'levothyrox',
};

function loadMedicationImageIndex(): Promise<Record<string, string>> {
  if (cachedIndexMap && Object.keys(cachedIndexMap).length > 0) {
    return Promise.resolve(cachedIndexMap);
  }
  if (pendingIndexFetch) return pendingIndexFetch;

  pendingIndexFetch = fetch('/images/medications/index.json')
    .then((res) => (res.ok ? res.json() : {}))
    .then((data: Record<string, string>) => {
      const normalized: Record<string, string> = {};
      if (data && typeof data === 'object') {
        for (const [k, v] of Object.entries(data)) {
          if (typeof v === 'string' && v.trim()) {
            normalized[k.toLowerCase().trim()] = v.trim();
            normalized[normalizeClinicalText(k).trim()] = v.trim();
            normalized[slugifyBrandName(k)] = v.trim();
          }
        }
      }
      if (Object.keys(normalized).length > 0) {
        cachedIndexMap = normalized;
      }
      pendingIndexFetch = null;
      return normalized;
    })
    .catch(() => {
      pendingIndexFetch = null;
      return {};
    });

  return pendingIndexFetch;
}

interface MedicationPhotoProps {
  medication: Medication;
  className?: string;
}

export const MedicationPhoto: React.FC<MedicationPhotoProps> = ({
  medication,
  className = 'h-36 w-full object-cover bg-zinc-100',
}) => {
  const [indexMap, setIndexMap] = useState<Record<string, string>>(cachedIndexMap || {});
  const [candidateIdx, setCandidateIdx] = useState<number>(0);

  useEffect(() => {
    let mounted = true;
    loadMedicationImageIndex().then((map) => {
      if (mounted) setIndexMap(map);
    });
    return () => {
      mounted = false;
    };
  }, []);

  const candidates = useMemo(() => {
    const list: string[] = [];
    if (medication.image_url && medication.image_url.trim()) {
      list.push(medication.image_url.trim());
    }
    if (medication.source_url && medication.source_url.startsWith('/images/')) {
      list.push(medication.source_url);
    }

    const brandSlug = slugifyBrandName(medication.brand_name || '');
    const genericFirstWord = slugifyBrandName(
      (medication.generic_name || '').split(/[\/,( ]/)[0] || ''
    );

    const fromIndex =
      indexMap[brandSlug] ||
      indexMap[(medication.brand_name || '').toLowerCase().trim()] ||
      (genericFirstWord ? indexMap[genericFirstWord] : undefined);
    if (fromIndex) list.push(fromIndex);

    if (brandSlug && PHOTO_SYNONYM_SLUGS[brandSlug]) {
      list.push(`/images/medications/${PHOTO_SYNONYM_SLUGS[brandSlug]}.jpg`);
    }
    if (genericFirstWord && PHOTO_SYNONYM_SLUGS[genericFirstWord]) {
      list.push(`/images/medications/${PHOTO_SYNONYM_SLUGS[genericFirstWord]}.jpg`);
    }
    if (brandSlug) {
      list.push(`/images/medications/${brandSlug}.jpg`);
    }

    return Array.from(new Set(list));
  }, [medication.brand_name, medication.generic_name, medication.image_url, medication.source_url, indexMap]);

  useEffect(() => {
    setCandidateIdx(0);
  }, [candidates.join('|')]);

  if (candidateIdx >= candidates.length || candidates.length === 0) {
    return (
      <div
        className={`${className} flex flex-col items-center justify-center bg-zinc-50 dark:bg-zinc-900 text-zinc-700 dark:text-zinc-300 px-4 text-center select-none`}
      >
        <div className="w-9 h-9 rounded-lg bg-white dark:bg-zinc-800 border border-zinc-200 dark:border-zinc-700 flex items-center justify-center mb-1.5">
          <Pill className="w-4 h-4 text-teal-600 dark:text-teal-400" />
        </div>
        <span className="font-semibold text-xs text-zinc-900 dark:text-zinc-100 line-clamp-1">
          {medication.brand_name}
        </span>
        <span className="font-mono text-[10px] text-teal-700 dark:text-teal-400 mt-0.5">
          US FDA SPL
        </span>
      </div>
    );
  }

  return (
    <img
      src={candidates[candidateIdx]}
      alt={medication.brand_name}
      onError={() => setCandidateIdx((prev) => prev + 1)}
      className={className}
    />
  );
};
