import type { Language, Medication } from '../types';

export interface SimpleCategory {
  id: 'ALL' | 'PAIN' | 'ANTIBIOTICS' | 'DIGESTION' | 'ALLERGY_ASTHMA' | 'CARDIO_METABOLIC' | 'OTHER';
  labelFr: string;
  labelEn: string;
  labelAr: string;
  badgeClass: string;
}

export const SIMPLE_CATEGORIES: SimpleCategory[] = [
  {
    id: 'ALL',
    labelFr: 'Tous',
    labelEn: 'All',
    labelAr: 'الكل',
    badgeClass: 'bg-zinc-100 text-zinc-700 border-zinc-200 dark:bg-zinc-800 dark:text-zinc-300 dark:border-zinc-700',
  },
  {
    id: 'PAIN',
    labelFr: 'Douleur & Fièvre',
    labelEn: 'Pain & Fever',
    labelAr: 'الألم والحمى',
    badgeClass: 'bg-teal-50 text-teal-800 border-teal-200 dark:bg-teal-950/50 dark:text-teal-300 dark:border-teal-800',
  },
  {
    id: 'ANTIBIOTICS',
    labelFr: 'Antibiotiques',
    labelEn: 'Antibiotics',
    labelAr: 'المضادات الحيوية',
    badgeClass: 'bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-950/50 dark:text-amber-300 dark:border-amber-800',
  },
  {
    id: 'DIGESTION',
    labelFr: 'Gastro & Digestion',
    labelEn: 'GI & Digestion',
    labelAr: 'الجهاز الهضمي',
    badgeClass: 'bg-emerald-50 text-emerald-800 border-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-300 dark:border-emerald-800',
  },
  {
    id: 'ALLERGY_ASTHMA',
    labelFr: 'Allergie & Respiratoire',
    labelEn: 'Allergy & Respiratory',
    labelAr: 'الحساسية والتنفس',
    badgeClass: 'bg-sky-50 text-sky-800 border-sky-200 dark:bg-sky-950/50 dark:text-sky-300 dark:border-sky-800',
  },
  {
    id: 'CARDIO_METABOLIC',
    labelFr: 'Cardio & Métabolisme',
    labelEn: 'Cardio & Metabolic',
    labelAr: 'القلب والتمثيل الغذائي',
    badgeClass: 'bg-rose-50 text-rose-800 border-rose-200 dark:bg-rose-950/50 dark:text-rose-300 dark:border-rose-800',
  },
  {
    id: 'OTHER',
    labelFr: 'Autres spécialités',
    labelEn: 'Other Specialties',
    labelAr: 'تخصصات أخرى',
    badgeClass: 'bg-zinc-100 text-zinc-700 border-zinc-200 dark:bg-zinc-800 dark:text-zinc-300 dark:border-zinc-700',
  },
];

const CATEGORY_KEYWORDS: Record<
  'PAIN' | 'ANTIBIOTICS' | 'DIGESTION' | 'ALLERGY_ASTHMA' | 'CARDIO_METABOLIC',
  string[]
> = {
  PAIN: [
    'antalg',
    'analges',
    'antipyr',
    'anti-inflam',
    'ains',
    'nsaid',
    'pain',
    'fever',
    'headache',
    'arthritis',
    'acetaminoph',
    'paracetam',
    'ibuprofen',
    'naproxen',
    'diclofenac',
    'celecoxib',
    'meloxicam',
    'ketorolac',
    'tramadol',
    'aspirin',
    'advil',
    'tylenol',
    'motrin',
    'aleve',
  ],
  ANTIBIOTICS: [
    'antibio',
    'antibact',
    'antimicrob',
    'anti-infect',
    'antiviral',
    'antifungal',
    'penicill',
    'cephalospor',
    'macrolid',
    'fluoroquinolon',
    'tetracycl',
    'amoxicil',
    'augmentin',
    'azithromyc',
    'ciproflox',
    'levoflox',
    'doxycyclin',
    'cephalexin',
    'clindamyc',
    'metronidaz',
    'sulfamethox',
    'fluconazol',
    'acyclovir',
  ],
  DIGESTION: [
    'gastro',
    'digest',
    'proton pump',
    'antacid',
    'acid reducer',
    'antidiarrh',
    'antiemet',
    'laxative',
    'reflux',
    'ulcer',
    'heartburn',
    'omeprazol',
    'esomeprazol',
    'pantoprazol',
    'lansoprazol',
    'famotidin',
    'ranitidin',
    'ondansetron',
    'loperamid',
    'bismuth',
    'docusate',
    'polyethylene glycol',
  ],
  ALLERGY_ASTHMA: [
    'allerg',
    'antihistamin',
    'asthm',
    'broncho',
    'respir',
    'nasal',
    'cough',
    'decongest',
    'cortico',
    'albuterol',
    'salbutamol',
    'fluticason',
    'budesonid',
    'montelukast',
    'cetirizin',
    'loratadin',
    'fexofenadin',
    'diphenhydramin',
    'prednison',
    'prednisolon',
    'guaifenesin',
    'dextromethorphan',
  ],
  CARDIO_METABOLIC: [
    'cardio',
    'hypertens',
    'blood pressure',
    'statin',
    'cholesterol',
    'lipid',
    'anticoagul',
    'antiplatel',
    'diuret',
    'beta-block',
    'diabet',
    'glycem',
    'insulin',
    'thyroid',
    'atorvastat',
    'rosuvastat',
    'simvastat',
    'amlodipin',
    'lisinopril',
    'losartan',
    'valsartan',
    'metoprolol',
    'carvedilol',
    'furosemid',
    'hydrochlorothiazid',
    'clopidogrel',
    'apixaban',
    'rivaroxaban',
    'warfarin',
    'metformin',
    'empagliflozin',
    'sitagliptin',
    'glipizid',
    'levothyrox',
  ],
};

export function isArabicText(text?: string | null): boolean {
  if (!text) return false;
  return /[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF]/.test(text);
}

export function normalizeClinicalText(value: string): string {
  return (value || '')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase();
}

export function getMedicationCategory(med: Medication): SimpleCategory {
  const haystack = normalizeClinicalText(
    `${med.brand_name} ${med.generic_name} ${med.therapeutic_class} ${med.purpose || ''} ${(
      med.active_ingredients || []
    ).join(' ')}`
  );

  for (const catId of [
    'ANTIBIOTICS',
    'DIGESTION',
    'ALLERGY_ASTHMA',
    'CARDIO_METABOLIC',
    'PAIN',
  ] as const) {
    if (CATEGORY_KEYWORDS[catId].some((kw) => haystack.includes(kw))) {
      return SIMPLE_CATEGORIES.find((c) => c.id === catId)!;
    }
  }
  return SIMPLE_CATEGORIES.find((c) => c.id === 'OTHER')!;
}

export function matchesSimpleCategory(med: Medication, categoryId: string): boolean {
  if (!categoryId || categoryId === 'ALL') return true;
  return getMedicationCategory(med).id === categoryId;
}

export function getCategoryLabel(cat: SimpleCategory, lang: Language): string {
  if (lang === 'fr') return cat.labelFr;
  if (lang === 'ar') return cat.labelAr;
  return cat.labelEn;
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
    const trimmed = (raw || '').trim();
    if (!trimmed) continue;
    const norm = normalizeClinicalText(trimmed);
    const isDuplicateOrCognate = keptNorms.some(
      (existing) =>
        existing === norm ||
        (existing.length >= 6 &&
          norm.length >= 6 &&
          Math.abs(existing.length - norm.length) <= 2 &&
          (existing.startsWith(norm) || norm.startsWith(existing)))
    );
    if (!isDuplicateOrCognate) {
      keptNorms.push(norm);
      unique.push(trimmed);
    }
  }
  return unique.join(' · ');
}

export function cleanPlainClinicalText(text?: string): string {
  if (!text) return '';
  return text
    .replace(/^ATC\s*Code\s*:\s*[A-Z0-9]+\s*[—\-·.]?\s*/gim, '')
    .replace(/What it does\s*\/\s*Mechanism\s*:\s*/gi, '')
    .replace(/Rôle thérapeutique\s*:\s*/gi, '')
    .trim();
}

export function slugifyBrandName(brandName: string): string {
  return normalizeClinicalText(brandName)
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '');
}
