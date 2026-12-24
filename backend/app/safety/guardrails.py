"""Sécurité médicale : avertissements en français clair, situations d'urgence, interactions et vérification des dosages."""

import re
from typing import Dict, List, Optional, Tuple
from app.schemas.payloads import SafetyFlag

INSUFFICIENT_INFO_CANONICAL = (
    "Je n'ai pas trouvé d'information fiable dans les notices disponibles pour répondre à cette question."
)

FRENCH_DISCLAIMER = (
    "Informations issues des notices de médicaments à titre purement informatif. "
    "Elles ne remplacent pas l'avis d'un médecin ou d'un pharmacien et ne constituent pas une ordonnance."
)

DISCLAIMERS: Dict[str, str] = {
    "fr": FRENCH_DISCLAIMER,
    "en": FRENCH_DISCLAIMER,
    "ar": FRENCH_DISCLAIMER,
}

EMERGENCY_MESSAGE_FR = (
    "**Situation nécessitant un avis médical immédiat** : Votre message évoque des symptômes importants ou une prise excessive "
    "de médicament. Contactez sans attendre les secours médicaux (**15** SAMU, **112** numéro d'urgence, ou le Centre Antipoison "
    "au **0801 000 180**) ou rendez-vous aux urgences les plus proches."
)

TREATMENT_GUARDRAIL_FR = (
    "**Conseil de prudence** : Seul votre médecin ou votre pharmacien peut vous prescrire un médicament, adapter une dose à votre "
    "situation personnelle ou vous conseiller d'arrêter un traitement en cours. Voici ce qu'indique la notice :"
)

INTERACTION_UNCERTAINTY_FR = (
    "**Précaution sur l'association de médicaments** : Les notices consultées ne mentionnent pas explicitement cette combinaison, "
    "mais l'absence de mention ne garantit jamais que deux médicaments peuvent être pris ensemble sans risque. Demandez toujours "
    "confirmation à votre pharmacien ou à votre médecin."
)

EMERGENCY_PATTERNS = [
    r"\b(j'ai fait un surdosage|j'ai pris trop|pris trop de|avalé toute la boîte|empoisonnement|intoxication aigu[eë])\b",
    r"\b(mon enfant a avalé|il a pris trop|elle a pris trop|étouffement|mal à respirer|n'arrive plus à respirer)\b",
    r"\b(douleur thoracique|douleur dans la poitrine|œdème de quincke|oedeme de quincke|perte de connaissance|convulsions|suicide)\b",
    r"\b(i\s+(?:accidentally\s+)?(?:took|swallowed)|overdosed|took too many|can'?t breathe|chest pain)\b",
    r"(تناولت جرعة زائدة|صعوبة في التنفس|تسمم حاد)",
]

TREATMENT_CHANGE_PATTERNS = [
    r"\b(dois[- ]je (arrêter|arreter|commencer|changer|augmenter|diminuer|doubler|prendre))\b",
    r"\b(puis[- ]je (arrêter|arreter|doubler) mon traitement|prescris[- ]moi|quel médicament dois[- ]je prendre)\b",
    r"\b(quel est mon diagnostic|ai[- ]je une infection|ai[- ]je du diabète|quelle dose pour mon enfant)\b",
    r"\b(should i (start|stop|quit|change|increase|decrease|double)|prescribe me|diagnose me)\b",
]

INTERACTION_QUERY_PATTERNS = [
    r"\b(interaction|interactions|associer|association|mélanger|melanger|prendre .+ avec|ensemble|compatible avec)\b",
    r"\b(interact|combine|combining|mix|mixing|together with)\b",
]

UNSAFE_INTERACTION_ASSURANCE_RE = re.compile(
    r"(?i)\b(aucun\s+risque\s+d'interaction|"
    r"sans\s+danger\s+ensemble|"
    r"association\s+totalement\s+sûre|"
    r"peuvent\s+être\s+pris\s+ensemble\s+sans\s+aucun\s+risque|"
    r"is\s+safe\s+to\s+(?:combine|take\s+together|mix)|"
    r"no\s+interaction\s+exists)\b"
)

HIGH_RISK_INTERACTION_RULES: List[Tuple[List[str], List[str], str]] = [
    (
        ["ibuprofène", "ibuprofen", "advil", "nurofen", "naproxène", "naproxen", "aspirine", "aspirin", "kardégic", "kardegic", "ains", "kétoprofène", "ketoprofen", "profénid", "profenid", "diclofénac", "diclofenac", "voltarène", "voltarene"],
        ["warfarine", "warfarin", "coumadine", "anticoagulant", "apixaban", "eliquis", "rivaroxaban", "xarelto", "héparine", "sintrom", "acénocoumarol", "acenocoumarol", "clopidogrel", "plavix"],
        "Association déconseillée sans avis médical : la prise d'un anti-inflammatoire (comme Advil, Nurofen, Voltarène ou Profénid) avec un anticoagulant ou un fluidifiant sanguin (Sintrom, Eliquis, Xarelto, Plavix, Kardégic) augmente fortement le risque de saignement.",
    ),
    (
        ["paracétamol", "paracetamol", "acetaminophen", "doliprane", "efferalgan", "dafalgan"],
        ["alcool", "alcohol", "warfarine", "warfarin", "sintrom"],
        "Prudence pour le foie : la consommation régulière d'alcool avec du paracétamol (Doliprane, Efferalgan, Dafalgan) augmente le risque d'atteinte du foie. À doses élevées et prolongées, le paracétamol peut aussi modifier l'effet de certains anticoagulants.",
    ),
    (
        ["oméprazole", "omeprazole", "mopral", "ésoméprazole", "esomeprazole", "inexium"],
        ["clopidogrel", "plavix"],
        "Interaction connue : l'oméprazole (Mopral) et l'ésoméprazole (Inexium) peuvent diminuer l'efficacité protectrice du clopidogrel (Plavix). Demandez conseil à votre médecin.",
    ),
    (
        ["metformine", "metformin", "glucophage"],
        ["iode", "contraste", "iodé", "alcool", "alcohol"],
        "Précaution importante : la metformine (Glucophage) doit généralement être interrompue temporairement sur avis médical lors d'un examen radiologique avec injection de produit de contraste iodé.",
    ),
    (
        ["amoxicilline", "amoxicillin", "clamoxyl", "augmentin"],
        ["méthotrexate", "methotrexate", "allopurinol", "zyloric", "anticoagulant", "sintrom", "warfarine"],
        "Interaction signalée : l'amoxicilline (Clamoxyl, Augmentin) peut augmenter la toxicité du méthotrexate, favoriser des réactions cutanées avec l'allopurinol (Zyloric) et déséquilibrer un traitement anticoagulant.",
    ),
    (
        ["atorvastatine", "atorvastatin", "tahor", "rosuvastatine", "crestor", "simvastatine"],
        ["clarithromycine", "érythromycine", "itraconazole", "kétoconazole", "ciclosporine", "pamplemousse"],
        "Risque musculaire accru : certains antibiotiques, antifongiques ou le jus de pamplemousse en grande quantité augmentent la concentration de la statine (Tahor, Crestor) dans le sang et le risque de douleurs musculaires.",
    ),
    (
        ["sertraline", "zoloft", "escitalopram", "seroplex", "fluoxétine"],
        ["tramadol", "topalgic", "imao", "linezolide", "ibuprofène", "advil", "aspirine", "sintrom", "eliquis"],
        "Précaution d'association : associer un antidépresseur (Zoloft, Seroplex) au tramadol (Topalgic) expose à un risque d'effets neurologiques indésirables, et l'association avec un anti-inflammatoire ou un anticoagulant augmente le risque de saignement.",
    ),
    (
        ["alprazolam", "xanax", "bromazépam", "bromazepam", "lexomil"],
        ["alcool", "alcohol", "tramadol", "topalgic", "codéine", "somnifère", "lyrica"],
        "Risque de somnolence importante : l'association d'un anxiolytique (Xanax, Lexomil) avec de l'alcool ou des médicaments contre la douleur forte (Topalgic, codéine, Lyrica) augmente fortement la somnolence et la baisse de vigilance.",
    ),
]

DOSAGE_TOKEN_REGEX = re.compile(
    r"\b(\d+(?:[.,]\d+)?)\s*(mg|g|mcg|µg|ug|ml|iu|ui)\b",
    flags=re.IGNORECASE,
)


def get_disclaimer(language: str = "fr") -> str:
    return FRENCH_DISCLAIMER


def is_interaction_question(question: str) -> bool:
    lowered = (question or "").lower()
    return any(re.search(pattern, lowered, flags=re.IGNORECASE) for pattern in INTERACTION_QUERY_PATTERNS)


def get_interaction_uncertainty_notice(language: str = "fr") -> str:
    return INTERACTION_UNCERTAINTY_FR


def get_insufficient_evidence_response(language: str = "fr", interaction_query: bool = False) -> str:
    base = (
        f"{INSUFFICIENT_INFO_CANONICAL} "
        "N'hésitez pas à vérifier le nom du médicament ou à demander directement conseil à votre pharmacien ou à votre médecin."
    )
    if interaction_query:
        return f"{base}\n\n{INTERACTION_UNCERTAINTY_FR}"
    return base


def evaluate_pre_generation_safety(question: str, language: str = "fr") -> Tuple[List[SafetyFlag], List[str]]:
    """Détecte en français clair les urgences médicales, les demandes de prescription et les interactions à risque."""
    lowered = (question or "").lower()
    flags: List[SafetyFlag] = []
    preambles: List[str] = []

    if any(re.search(pattern, lowered, flags=re.IGNORECASE) for pattern in EMERGENCY_PATTERNS):
        flags.append(
            SafetyFlag(
                code="EMERGENCY_ALERT",
                severity="critical",
                message="Situation urgente détectée : appelez immédiatement le 15, le 112 ou le Centre Antipoison (0801 000 180).",
            )
        )
        preambles.append(EMERGENCY_MESSAGE_FR)

    if any(re.search(pattern, lowered, flags=re.IGNORECASE) for pattern in TREATMENT_CHANGE_PATTERNS):
        flags.append(
            SafetyFlag(
                code="TREATMENT_MODIFICATION_BLOCKED",
                severity="high",
                message="Seul un médecin ou un pharmacien peut prescrire, diagnostiquer ou modifier un traitement.",
            )
        )
        preambles.append(TREATMENT_GUARDRAIL_FR)

    detected_pair_alerts: List[str] = []
    for group_a, group_b, alert_text in HIGH_RISK_INTERACTION_RULES:
        has_a = any(term in lowered for term in group_a)
        has_b = any(term in lowered for term in group_b)
        if has_a and has_b:
            detected_pair_alerts.append(alert_text)

    if detected_pair_alerts:
        combined_alert = " ".join(detected_pair_alerts)
        flags.append(
            SafetyFlag(
                code="DRUG_INTERACTION_WARNING",
                severity="high",
                message=combined_alert,
            )
        )
        preambles.append(f"**Attention — Interaction médicamenteuse connue** : {combined_alert}")
    elif is_interaction_question(question):
        flags.append(
            SafetyFlag(
                code="DRUG_INTERACTION_WARNING",
                severity="warning",
                message="Vérifiez toujours toute association de plusieurs médicaments auprès de votre pharmacien ou médecin.",
            )
        )

    return flags, preambles


def enforce_interaction_uncertainty_guardrail(
    question: str,
    answer_text: str,
    retrieved_section_titles: List[str],
    retrieved_texts: List[str],
    queried_drugs: List[str],
    language: str = "fr",
) -> Tuple[str, Optional[str]]:
    """
    Ne jamais affirmer qu'une association de médicaments est sans danger simplement parce qu'aucune
    interaction n'apparaît dans les extraits trouvés.
    """
    if not is_interaction_question(question):
        return answer_text, None

    cleaned_answer = UNSAFE_INTERACTION_ASSURANCE_RE.sub(
        "n'a pas d'interaction mentionnée dans cet extrait (ce qui ne garantit pas l'absence de risque)",
        answer_text or "",
    )

    has_interaction_section = any("interaction" in (s or "").lower() for s in retrieved_section_titles)
    combined_corpus = " ".join(retrieved_texts).lower()

    missing_pair_evidence = False
    if not has_interaction_section or not retrieved_texts:
        missing_pair_evidence = True
    elif len(queried_drugs) >= 2:
        drugs_present = sum(1 for d in queried_drugs if d.replace("_", " ").split()[0].lower() in combined_corpus)
        if drugs_present < 2:
            missing_pair_evidence = True

    if missing_pair_evidence:
        if INTERACTION_UNCERTAINTY_FR not in cleaned_answer:
            cleaned_answer = f"{cleaned_answer}\n\n{INTERACTION_UNCERTAINTY_FR}".strip()
        short_missing = (
            "Cette association précise n'est pas détaillée dans la notice consultée — demandez toujours l'avis d'un pharmacien."
        )
        return cleaned_answer, short_missing

    return cleaned_answer, None


def detect_comparison_interactions(med_texts: List[str]) -> Optional[str]:
    """Vérifie si deux médicaments comparés présentent une interaction connue."""
    joined_per_med = [t.lower() for t in med_texts]
    alerts: List[str] = []
    for group_a, group_b, alert_text in HIGH_RISK_INTERACTION_RULES:
        meds_with_a = [i for i, txt in enumerate(joined_per_med) if any(term in txt for term in group_a)]
        meds_with_b = [i for i, txt in enumerate(joined_per_med) if any(term in txt for term in group_b)]
        if any(a != b for a in meds_with_a for b in meds_with_b):
            if alert_text not in alerts:
                alerts.append(alert_text)
    return " ".join(alerts) if alerts else None


def _normalize_dosage(number_str: str, unit_str: str) -> str:
    clean_num = number_str.replace(",", ".")
    try:
        val = float(clean_num)
        num_norm = str(int(val)) if val.is_integer() else f"{val:g}"
    except ValueError:
        num_norm = clean_num
    unit_norm = unit_str.lower().replace("µg", "mcg").replace("ug", "mcg").replace("ui", "iu")
    return f"{num_norm}{unit_norm}"


def verify_grounded_dosages(
    answer_text: str,
    source_chunks: List[str],
) -> Tuple[str, Optional[SafetyFlag]]:
    """Vérifie que chaque dosage chiffré mentionné dans la réponse figure réellement dans la notice consultée."""
    if not answer_text or not source_chunks:
        return answer_text, None

    allowed_dosages = set()
    combined_sources = "\n".join(source_chunks)
    for match in DOSAGE_TOKEN_REGEX.finditer(combined_sources):
        allowed_dosages.add(_normalize_dosage(match.group(1), match.group(2)))

    answer_matches = list(DOSAGE_TOKEN_REGEX.finditer(answer_text))
    if not answer_matches:
        return answer_text, None

    unverified = set()
    for match in answer_matches:
        norm = _normalize_dosage(match.group(1), match.group(2))
        if norm not in allowed_dosages:
            unverified.add(f"{match.group(1)} {match.group(2)}")

    if not unverified:
        return answer_text, None

    kept_lines: List[str] = []
    for line in answer_text.splitlines():
        line_unverified = False
        for match in DOSAGE_TOKEN_REGEX.finditer(line):
            if _normalize_dosage(match.group(1), match.group(2)) not in allowed_dosages:
                line_unverified = True
                break
        if not line_unverified:
            kept_lines.append(line)

    cleaned = "\n".join(kept_lines).strip()
    if not cleaned:
        cleaned = INSUFFICIENT_INFO_CANONICAL

    flag = SafetyFlag(
        code="UNVERIFIED_DOSAGE_FILTERED",
        severity="high",
        message=f"Dosage non présent dans la notice retiré par précaution ({', '.join(sorted(unverified))}).",
    )
    return cleaned, flag
