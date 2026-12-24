"""Automatic Multilingual Query Detection (FR / EN / AR) and Out-of-Domain Pharmaceutical Guard."""

import re
from typing import Literal, Optional, Set

ARABIC_SCRIPT_RE = re.compile(r"[\u0600-\u06FF]")
FRENCH_DIACRITICS_RE = re.compile(r"[éèêëàâùûüôîïçœæÉÈÊËÀÂÙÛÜÔÎÏÇŒÆ]")
WORD_TOKEN_RE = re.compile(r"[a-zA-ZÀ-ÿ']+")

FRENCH_MARKERS: Set[str] = {
    "quel", "quels", "quelle", "quelles", "qu'est", "qu'est-ce", "c'est", "est-ce", "est-il",
    "sont", "dans", "pour", "avec", "sans", "chez", "mais", "comme", "contre", "entre",
    "effets", "effet", "secondaires", "secondaire", "indésirables", "indesirables",
    "indésirable", "indesirable", "contre-indications", "contre-indication",
    "médicament", "medicament", "médicaments", "medicaments", "posologie", "utilisé", "utilise",
    "utilisée", "utilisee", "sert", "comment", "prendre", "combien", "pourquoi", "quand",
    "grossesse", "enceinte", "allaitement", "surdosage", "précautions", "precautions",
    "mises", "mise", "garde", "douleur", "douleurs", "fièvre", "fievre", "ordonnance",
    "notice", "comprimé", "comprime", "comprimés", "gélule", "gelule", "adulte", "enfant",
    "enfants", "peut-on", "puis-je", "dois-je", "faut-il", "traitement", "maladie",
    "risques", "risque", "associer", "mélanger", "melanger", "symptômes", "symptomes",
    "pharmacologie", "mécanisme", "mecanisme", "substances", "actives", "résumé", "resume",
    "bonjour", "merci", "pouvez-vous", "expliquer", "donnez", "liste",
}

FRENCH_PHRASES = (
    "qu'est-ce",
    "qu est ce",
    "c'est quoi",
    "a quoi sert",
    "à quoi sert",
    "effets secondaires",
    "effets indesirables",
    "effets indésirables",
    "contre-indication",
    "contre indication",
    "mises en garde",
    "comment prendre",
    "peut-on prendre",
    "femme enceinte",
)

ENGLISH_MARKERS: Set[str] = {
    "what", "which", "how", "does", "can", "should", "could", "would", "when", "where",
    "who", "whom", "whose", "why", "are", "is", "the", "this", "that", "these", "those",
    "with", "from", "about", "between", "during", "before", "after", "while", "without",
    "used", "uses", "side", "effects", "adverse", "reactions", "warnings", "warning",
    "dosage", "dosing", "dose", "contraindications", "contraindication", "pregnancy",
    "pregnant", "breastfeeding", "lactation", "overdose", "overdosage", "medicine",
    "medicines", "medication", "medications", "drug", "drugs", "tablet", "tablets",
    "take", "taking", "taken", "recommended", "approved", "label", "leaflet", "purpose",
    "pharmacology", "active", "ingredients", "ingredient", "interactions", "interact",
    "combine", "mixing", "explain", "tell", "give", "summary", "summarize", "children",
    "adults", "adult", "pediatric", "liver", "kidney", "bleeding", "pain", "fever",
}

ENGLISH_PHRASES = (
    "what is",
    "what are",
    "used for",
    "side effects",
    "adverse reactions",
    "how to take",
    "can i take",
    "should i",
    "drug interactions",
    "fda label",
    "warnings and precautions",
    "dosage and administration",
)

PHARMA_DOMAIN_ANCHORS: Set[str] = {
    "mg", "mcg", "ml", "tablet", "tablets", "capsule", "capsules", "comprimé", "comprime",
    "gélule", "gelule", "sirop", "dose", "dosage", "dosing", "posologie", "posology",
    "medicine", "medication", "drug", "médicament", "medicament", "dwa", "دواء", "أدوية",
    "الدواء", "جرعة", "الجرعة", "أعراض", "موانع", "تفاعلات", "الحمل", "الرضاعة", "تسمم",
    "side effect", "side effects", "effets secondaires", "effets indésirables", "adverse",
    "contraindication", "contraindications", "contre-indication", "contre-indications",
    "interaction", "interactions", "warning", "warnings", "precaution", "precautions",
    "précautions", "pregnancy", "pregnant", "grossesse", "enceinte", "allaitement",
    "breastfeeding", "lactation", "overdose", "overdosage", "surdosage", "indication",
    "indications", "pharmacology", "pharmacologie", "active ingredient", "principe actif",
    "substance", "fda", "openfda", "dailymed", "rxnorm", "rxcui", "ndc", "leaflet", "notice",
    "monograph", "monographie", "antibiotic", "antibiotique", "analgesic", "antalgique",
    "nsaid", "ains", "statin", "statine", "anticoagulant", "antihistamine", "insulin",
    "pain", "douleur", "fever", "fièvre", "fievre", "infection", "allergy", "allergie",
    "symptom", "symptôme", "treatment", "traitement", "therapy", "patient", "physician",
    "pharmacist", "pharmacien", "médecin", "medecin", "doctor", "prescription", "ordonnance",
    "prescribed", "liver", "hepatic", "renal", "kidney", "stomach", "gastric", "heart",
    "blood", "pressure", "hypertension", "diabetes", "diabète", "asthma", "asthme",
}

OUT_OF_DOMAIN_PATTERNS = [
    # Programming & software engineering tasks
    r"\b(write\s+(?:a\s+)?(?:python|javascript|typescript|java|c\+\+|sql|html|css|bash|react)\b|"
    r"code\s+in\s+(?:python|javascript|java)|binary\s+search\s+tree|fibonacci|leetcode|dockerfile|kubernetes|regex\s+for)\b",
    # Sports, games, entertainment
    r"\b(who\s+won\s+the\s+(?:world\s+cup|champions\s+league|super\s+bowl|nba)|"
    r"football\s+match|soccer\s+score|champions\s+league|lionel\s+messi|cristiano\s+ronaldo|gta\s+6|minecraft)\b",
    # Cooking & culinary recipes
    r"\b(recipe\s+for\s+(?:pizza|cake|pasta|couscous|pancakes|cookies|lasagna)|"
    r"recette\s+(?:de\s+|du\s+|des\s+)(?:gâteau|gateau|pizza|crêpes|crepes|couscous|tarte)|"
    r"how\s+to\s+bake\s+a\s+cake|comment\s+cuisiner)\b",
    # Weather, geography capitals, politics, finance/crypto
    r"\b(weather\s+forecast|météo\s+à|meteo\s+a|capital\s+of\s+(?:france|spain|japan|brazil|canada)|"
    r"capitale\s+de\s+la\s+france|who\s+is\s+the\s+president\s+of|qui\s+est\s+le\s+président|"
    r"bitcoin\s+price|ethereum\s+price|stock\s+market\s+prediction)\b",
    # Pure math homework
    r"\b(solve\s+the\s+(?:equation|integral|derivative)|résoudre\s+l'équation|"
    r"pythagorean\s+theorem|théorème\s+de\s+pythagore|matrix\s+multiplication)\b",
    # Arabic clearly off-topic queries
    r"(وصفة\s+طبخ|طريقة\s+تحضير\s+كيك|من\s+فاز\s+بكأس\s+العالم|حالة\s+الطقس\s+اليوم|اكتب\s+كود\s+بايثون|عاصمة\s+فرنسا)",
]


def detect_query_language(
    text: str,
    fallback: Optional[Literal["fr", "en", "ar"]] = "fr",
) -> Literal["fr", "en", "ar"]:
    """
    Automatically detect whether a user's question is in Arabic ('ar'), French ('fr'), or English ('en').
    Falls back to `fallback` (default 'fr') only when the input has no distinguishing language tokens
    (e.g. a bare single drug name like 'Ibuprofen').
    """
    cleaned = (text or "").strip()
    default_lang: Literal["fr", "en", "ar"] = (
        fallback if fallback in ("fr", "en", "ar") else "fr"  # type: ignore[assignment]
    )
    if not cleaned:
        return default_lang

    # 1. Arabic script detection
    arabic_chars = len(ARABIC_SCRIPT_RE.findall(cleaned))
    if arabic_chars >= 2:
        return "ar"

    lowered = cleaned.lower().replace("’", "'")
    tokens = [t.strip("'") for t in WORD_TOKEN_RE.findall(lowered) if t.strip("'")]

    fr_score = 0.0
    en_score = 0.0

    # French diacritics are a strong signal
    diacritic_count = len(FRENCH_DIACRITICS_RE.findall(cleaned))
    if diacritic_count > 0:
        fr_score += 2.5 + min(3.0, diacritic_count * 0.8)

    # French apostrophe contractions (l'ibuprofène, d'aspirine, qu'est, c'est, n'est)
    if re.search(r"\b(?:l'|d'|qu'|c'|n'|s'|j'|m')[a-zà-ÿ]{2,}", lowered):
        fr_score += 2.5

    for phrase in FRENCH_PHRASES:
        if phrase in lowered:
            fr_score += 3.0

    for phrase in ENGLISH_PHRASES:
        if phrase in lowered:
            en_score += 3.0

    for tok in tokens:
        if tok in FRENCH_MARKERS:
            fr_score += 1.5
        if tok in ENGLISH_MARKERS:
            en_score += 1.5

    # Common short grammatical words
    fr_func = {"le", "la", "les", "un", "une", "des", "du", "de", "et", "ou", "est", "sur", "aux", "par", "ne", "pas"}
    en_func = {"the", "a", "an", "of", "and", "or", "in", "on", "to", "for", "by", "not", "be", "it", "its"}
    for tok in tokens:
        if tok in fr_func:
            fr_score += 0.9
        if tok in en_func:
            en_score += 0.9

    if fr_score == 0.0 and en_score == 0.0:
        return default_lang

    if fr_score > en_score:
        return "fr"
    if en_score > fr_score:
        return "en"
    return default_lang


def is_out_of_domain_query(text: str) -> bool:
    """
    Detect clearly non-pharmaceutical / off-topic general-knowledge questions (sports, coding,
    recipes, weather, politics, math homework) so MediRAG refuses cleanly without hallucinating
    from ungrounded general LLM knowledge.
    """
    cleaned = (text or "").strip()
    if not cleaned:
        return False

    lowered = cleaned.lower()

    # Never block if any recognized pharmaceutical/clinical term or drug mention is present
    if any(anchor in lowered for anchor in PHARMA_DOMAIN_ANCHORS):
        return False

    try:
        from app.retrieval.query_rewriter import extract_drug_mentions

        if extract_drug_mentions(cleaned):
            return False
    except Exception:
        pass

    return any(re.search(pat, lowered, flags=re.IGNORECASE) for pat in OUT_OF_DOMAIN_PATTERNS)


def get_out_of_domain_response(language: Literal["fr", "en", "ar"] = "fr") -> str:
    """Return a clean, localized scope-refusal message containing the canonical insufficient-evidence notice."""
    from app.safety.guardrails import INSUFFICIENT_INFO_CANONICAL

    if language == "fr":
        return (
            f"{INSUFFICIENT_INFO_CANONICAL}\n\n"
            "**Hors périmètre pharmaceutique (MediRAG)** : Cette question ne porte pas sur un médicament, "
            "une notice réglementaire OpenFDA ou un document pharmaceutique PDF importé. MediRAG répond "
            "exclusivement aux questions relatives aux médicaments à partir de sources vérifiées."
        )
    if language == "ar":
        return (
            f"{INSUFFICIENT_INFO_CANONICAL}\n\n"
            "**خارج النطاق الدوائي (MediRAG)**: هذا السؤال لا يتعلق بالأدوية أو نشرات OpenFDA الرسمية أو الوثائق الصيدلانية المرفوعة. "
            "يجيب نظام MediRAG حصرياً عن الاستفسارات الدوائية الموثقة."
        )
    return (
        f"{INSUFFICIENT_INFO_CANONICAL}\n\n"
        "**Out of Pharmaceutical Scope (MediRAG)**: This question is outside the pharmaceutical and drug-labeling "
        "domain. MediRAG answers exclusively medication-related questions grounded in official OpenFDA drug notices "
        "and uploaded pharmaceutical PDFs."
    )


def get_translation_provenance_notice(
    answer_language: str,
    original_source_language: str = "en",
    is_openfda: bool = True,
) -> Optional[str]:
    """
    Explicitly disclose when an English original regulatory document (e.g. US OpenFDA SPL)
    is summarized/presented in French or Arabic so the system never pretends the source itself was non-English.
    """
    ans_lang = (answer_language or "en").lower()
    src_lang = (original_source_language or "en").lower()
    if ans_lang == src_lang:
        return None

    src_label_fr = "anglais (US FDA / OpenFDA)" if is_openfda and src_lang == "en" else src_lang.upper()
    src_label_ar = "الإنجليزية (US FDA / OpenFDA)" if is_openfda and src_lang == "en" else src_lang.upper()
    src_label_en = "English (US FDA / OpenFDA)" if is_openfda and src_lang == "en" else src_lang.upper()

    if ans_lang == "fr":
        return (
            f"Note linguistique : Cette synthèse est présentée en français à partir de documents sources "
            f"originaux rédigés en {src_label_fr} ; les extraits cités conservent leur texte original."
        )
    if ans_lang == "ar":
        return (
            f"ملاحظة لغوية: قُدِّم هذا الملخص باللغة العربية استناداً إلى وثائق مرجعية أصلية باللغة {src_label_ar}؛ "
            "وتحتفظ المقاطع المستشهد بها بنصها الأصلي."
        )
    return (
        f"Language Notice: This answer is presented in English from original source documents in {src_label_en}; "
        "cited excerpts preserve their verbatim source language."
    )
