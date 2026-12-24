import type { Medication } from '../types';

export interface FrenchCategory {
  id:
    | 'ALL'
    | 'PAIN'
    | 'ANTIBIOTICS'
    | 'DIGESTION'
    | 'ALLERGY_ASTHMA'
    | 'CARDIO'
    | 'DIABETES'
    | 'OTHER';
  label: string;
}

export const FRENCH_CATEGORIES: FrenchCategory[] = [
  { id: 'ALL', label: 'Tous' },
  { id: 'PAIN', label: 'Douleur et fièvre' },
  { id: 'ANTIBIOTICS', label: 'Antibiotiques' },
  { id: 'DIGESTION', label: 'Estomac et digestion' },
  { id: 'ALLERGY_ASTHMA', label: 'Allergies et asthme' },
  { id: 'CARDIO', label: 'Cœur et tension' },
  { id: 'DIABETES', label: 'Diabète' },
  { id: 'OTHER', label: 'Autres' },
];

export function normalizeClinicalText(value: string): string {
  return (value || '')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase();
}

export function getFrenchCategoryId(med: Medication): FrenchCategory['id'] {
  const h = normalizeClinicalText(
    `${med.therapeutic_class} ${med.brand_name} ${med.generic_name} ${med.purpose || ''}`
  );
  if (/antibio|antibact|infect|amoxicil|augmentin|clamoxyl|zithromax|ciprox|flagyl|orelox|rocephin|pyostacin|bactrim|monuril/.test(h)) {
    return 'ANTIBIOTICS';
  }
  if (/estomac|digest|gastro|reflux|diarrh|spasfon|mopral|inexium|pantozol|gaviscon|smecta|imodium|motilium|tiorfan|omeprazol/.test(h)) {
    return 'DIGESTION';
  }
  if (/allerg|asthm|respir|broncho|rhinit|ventolin|seretid|symbicort|celesten|solupred|aerius|zyrtec|claritin|salbutamol|cetirizin/.test(h)) {
    return 'ALLERGY_ASTHMA';
  }
  if (/diabet|glycem|insulin|glucophag|diamicron|lantus|jardianc|januvia|metformin/.test(h)) {
    return 'DIABETES';
  }
  if (/coeur|cardio|tension|hypertens|cholest|statin|anticoagul|antiagreg|tahor|crestor|amlor|tareg|cozaar|triatec|kardegic|plavix|sintrom|eliquis|xarelto|lasilix|cardensiel/.test(h)) {
    return 'CARDIO';
  }
  if (/douleur|fievre|antalg|anti-inflam|ains|paracetam|ibuprofen|doliprane|efferalgan|dafalgan|advil|nurofen|voltaren|profenid|topalgic|acupan/.test(h)) {
    return 'PAIN';
  }
  return 'OTHER';
}

export function getFrenchCategoryLabel(med: Medication): string {
  const rawClass = (med.therapeutic_class || '').trim();
  if (rawClass && !/fda|prescription|otc|medicine|label/i.test(rawClass)) {
    return rawClass;
  }
  const catId = getFrenchCategoryId(med);
  return FRENCH_CATEGORIES.find((c) => c.id === catId)?.label || 'Médicament';
}

export function matchesFrenchCategory(med: Medication, categoryId: string): boolean {
  if (!categoryId || categoryId === 'ALL') return true;
  return getFrenchCategoryId(med) === categoryId;
}

export function formatSimpleGenericName(med: Medication): string {
  const raw = (med.generic_name || '').replace(/\s*\([^)]*\)\s*$/, '').trim();
  if (raw) return raw;
  return formatActiveIngredients(med.active_ingredients);
}

export function formatActiveIngredients(ingredients?: string[]): string {
  if (!ingredients || ingredients.length === 0) return '';
  const keptNorms: string[] = [];
  const unique: string[] = [];
  for (const raw of ingredients) {
    const trimmed = (raw || '').replace(/\s*\([^)]*\)\s*$/, '').trim();
    if (!trimmed) continue;
    const norm = normalizeClinicalText(trimmed);
    const isDup = keptNorms.some(
      (ex) =>
        ex === norm ||
        (ex.length >= 6 &&
          norm.length >= 6 &&
          Math.abs(ex.length - norm.length) <= 2 &&
          (ex.startsWith(norm) || norm.startsWith(ex)))
    );
    if (!isDup) {
      keptNorms.push(norm);
      unique.push(trimmed);
    }
  }
  return unique.join(' / ');
}

export function cleanPlainClinicalText(text?: string): string {
  if (!text) return '';
  return text
    .replace(/\[Source\s+\d+\]/gi, '')
    .replace(/^ATC\s*Code\s*:\s*[A-Z0-9]+\s*[—\-·.]?\s*/gim, '')
    .trim();
}

export function cleanNoticeTitle(title?: string): string {
  if (!title) return 'Notice du médicament';
  return title
    .replace(/\s*[—\-|]\s*(Official\s*)?(US\s*)?(OpenFDA|FDA|SPL).*$/i, '')
    .replace(/\s*\(OpenFDA.*\)$/i, '')
    .trim();
}

export function translateSectionToFrench(section?: string): string {
  if (!section) return 'Extrait de la notice';
  const map: Record<string, string> = {
    'General Overview': 'Présentation',
    Purpose: 'À quoi ça sert',
    Indications: 'Indications',
    'Indications & Usage': 'Indications',
    'Posology & Dosage': 'Posologie',
    'Dosage & Administration': 'Posologie',
    Contraindications: 'Contre-indications',
    'Warnings & Precautions': 'Précautions',
    'Side Effects': 'Effets indésirables',
    'Adverse Reactions': 'Effets indésirables',
    'Drug Interactions': 'Interactions',
    'Clinical Pharmacology': 'Mode d’action',
    Pregnancy: 'Grossesse et allaitement',
    Overdosage: 'Surdosage',
  };
  return map[section.trim()] || section.trim();
}
