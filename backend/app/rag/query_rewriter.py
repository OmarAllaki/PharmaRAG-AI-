"""Conversation-aware query rewriting and multilingual pharmaceutical synonym expansion (EN / FR / AR)."""

import re
from typing import Dict, List, Tuple

KNOWN_DRUG_ALIASES: Dict[str, List[str]] = {
    "paracetamol": ["paracetamol", "paracétamol", "acetaminophen", "doliprane", "dafalgan", "efferalgan", "باراسيتامول", "دوليبران"],
    "ibuprofen": ["ibuprofen", "ibuprofène", "advil", "nurofen", "إيبوبروفين", "أدفيل"],
    "amoxicillin": ["amoxicillin", "amoxicilline", "clamoxyl", "أموبيسيلين", "أموكسيسيلين", "كلاموكسيل"],
    "metformin": ["metformin", "metformine", "glucophage", "ميتفورمين", "جلوكوفاج"],
    "omeprazole": ["omeprazole", "oméprazole", "mopral", "أوميبرازول", "موبرال"],
    "atorvastatin": ["atorvastatin", "atorvastatine", "lipitor", "tahor", "أتورفاستاتين", "ليبيتور"],
}

CLINICAL_INTENT_SYNONYMS: List[Tuple[List[str], str]] = [
    (
        ["contraindication", "contraindications", "contre-indication", "contre-indications", "do not take", "ne jamais prendre", "موانع الاستعمال", "يمنع استعماله"],
        "contraindications do not take pregnancy allergy",
    ),
    (
        ["side effect", "side effects", "adverse", "effets indésirables", "effets secondaires", "الأعراض الجانبية", "الآثار الجانبية"],
        "side effects adverse reactions undesirable effects",
    ),
    (
        ["dosage", "dose", "posology", "posologie", "how to take", "comment prendre", "الجرعة", "طريقة الاستعمال"],
        "posology dosage administration adult maximum daily dose",
    ),
    (
        ["used for", "indication", "indications", "sert à quoi", "utilisé pour", "دواعي الاستعمال", "لماذا يستخدم"],
        "therapeutic indications used for treatment",
    ),
    (
        ["precaution", "precautions", "warning", "warnings", "précautions", "mise en garde", "تحذيرات", "احتياطات"],
        "warnings and precautions special warnings monitoring",
    ),
    (
        ["interaction", "interactions", "combine", "mix", "associer", "تفاعلات", "تفاعل"],
        "drug interactions other medicines concomitant use",
    ),
]

PRONOUN_TRIGGERS = re.compile(
    r"\b(it|its|this medication|this drug|this medicine|ce médicament|ses|son|sa|celui-ci|هذا الدواء|أعراضه|موانعه|جرعته)\b",
    flags=re.IGNORECASE,
)


def extract_drug_mentions(text: str) -> List[str]:
    lowered = text.lower()
    found: List[str] = []
    for canonical, aliases in KNOWN_DRUG_ALIASES.items():
        if any(alias in lowered for alias in aliases):
            found.append(canonical)
    return found


def rewrite_contextual_query(
    question: str,
    conversation_history: List[Tuple[str, str]],
) -> str:
    """
    1. Resolve pronouns ('its contraindications', 'ses effets secondaires', 'موانعه') using prior conversation turns.
    2. Append canonical drug aliases & cross-lingual clinical section keywords to maximize hybrid recall across EN/FR/AR leaflets.
    """
    base_query = question.strip()
    current_drugs = extract_drug_mentions(base_query)

    # Resolve missing drug entity from conversation history if query references pronouns or lacks explicit drug subject
    context_drugs: List[str] = []
    if not current_drugs and conversation_history:
        for _, prev_text in reversed(conversation_history[-6:]):
            prev_drugs = extract_drug_mentions(prev_text)
            if prev_drugs:
                context_drugs = prev_drugs
                break

    expansions: List[str] = []

    if context_drugs and (PRONOUN_TRIGGERS.search(base_query) or len(base_query.split()) <= 9):
        for drug in context_drugs:
            expansions.extend(KNOWN_DRUG_ALIASES[drug][:3])

    for drug in current_drugs:
        expansions.extend(KNOWN_DRUG_ALIASES[drug][:3])

    lowered_q = base_query.lower()
    for triggers, expansion_terms in CLINICAL_INTENT_SYNONYMS:
        if any(trig in lowered_q for trig in triggers):
            expansions.append(expansion_terms)

    if not expansions:
        return base_query

    dedup_expansions: List[str] = []
    for term in expansions:
        if term.lower() not in lowered_q and term not in dedup_expansions:
            dedup_expansions.append(term)

    if not dedup_expansions:
        return base_query

    return f"{base_query} [{' '.join(dedup_expansions)}]"
