"""Medical Safety System: pre-generation triage, interaction checks, and post-generation dosage grounding verification."""

import re
from typing import Dict, List, Optional, Tuple
from app.schemas.payloads import SafetyFlag

INSUFFICIENT_INFO_CANONICAL = "I don't have enough reliable information to answer this question."

DISCLAIMERS: Dict[str, str] = {
    "en": (
        "Medical Disclaimer: PharmaRAG AI provides informational summaries strictly derived from indexed "
        "pharmaceutical documents. It does not provide medical advice, diagnosis, or treatment prescriptions, "
        "and never replaces consultation with a licensed physician or pharmacist."
    ),
    "fr": (
        "Avertissement Médical : PharmaRAG AI fournit uniquement des informations documentaires issues de notices "
        "et référentiels pharmaceutiques officiels. Cet outil ne remplace jamais l'avis d'un médecin ou d'un "
        "pharmacien et ne constitue pas une prescription médicale."
    ),
    "ar": (
        "إخلاء مسؤولية طبي: يقدم نظام PharmaRAG AI معلومات توثيقية مستندة حصرياً إلى النشرات الدوائية المعتمدة. "
        "لا يُعد هذا النظام بديلاً عن استشارة الطبيب أو الصيدلي ولا يقدم وصفات علاجية."
    ),
}

EMERGENCY_MESSAGES: Dict[str, str] = {
    "en": (
        "**URGENT MEDICAL EMERGENCY NOTICE**: Your message mentions symptoms or circumstances that may represent "
        "a life-threatening medical emergency or overdose. **Contact emergency medical services immediately** "
        "(call **911** in the US, **112** in Europe, **15** SAMU in France/Morocco, or your local Poison Control Center). "
        "Do not wait for an AI response before seeking urgent medical care."
    ),
    "fr": (
        "**ALERTE URGENCE MÉDICALE** : Votre message évoque une situation pouvant constituer une urgence vitale "
        "ou un surdosage. **Contactez immédiatement les services d'urgence médicale** (**15** SAMU, **112** Urgences "
        "européennes, **0801 000 180** Centre Antipoison au Maroc, ou **911**). Ne retardez pas votre prise en charge."
    ),
    "ar": (
        "**تنبيه طوارئ طبية عاجلة**: يشير سؤالك إلى حالة قد تمثل طوارئ طبية خطيرة أو جرعة زائدة. "
        "**يرجى الاتصال فوراً بخدمات الإسعاف والطوارئ الطبية** (الرقم **15** للإسعاف، أو **112**، أو **0801 000 180** "
        "مركز محاربة التسمم بالمغرب، أو **911**). لا تنتظر رداً آلياً قبل طلب الرعاية العاجلة."
    ),
}

TREATMENT_GUARDRAIL_MESSAGES: Dict[str, str] = {
    "en": (
        "**Clinical Safety Notice**: I cannot recommend starting, stopping, prescribing, or modifying a medication "
        "regimen or dosage. Only a qualified physician or pharmacist evaluating your clinical history can make "
        "treatment decisions. Below are the documented facts from the official pharmaceutical sources, if available:"
    ),
    "fr": (
        "**Sécurité Clinique** : Je ne peux jamais recommander de commencer, d'arrêter, de prescrire ou de modifier "
        "un traitement ou une posologie. Seul votre médecin ou pharmacien peut adapter votre traitement. Voici "
        "uniquement les informations figurant dans les documents officiels :"
    ),
    "ar": (
        "**تنبيه السلامة السريرية**: لا يمكنني التوصية ببدء أو إيقاف أو تغيير أي علاج دوائي أو تعديل الجرعة. "
        "الطبيب المعالج أو الصيدلي وحدهما مخولان باتخاذ القرار العلاجي. فيما يلي المعلومات الموثقة في النشرات الرسمية فقط:"
    ),
}

EMERGENCY_PATTERNS = [
    r"\b(overdose|overdosed|took too many|swallowed whole bottle|poisoning|poisoned)\b",
    r"\b(anaphylaxis|anaphylactic|can'?t breathe|cannot breathe|difficulty breathing|throat swelling|chest pain)\b",
    r"\b(unconscious|seizure|convulsions|suicide|suicidal|kill myself|self[- ]harm)\b",
    r"\b(surdosage|pris trop de|empoisonnement|intoxication aigu[eë]|étouffement|mal à respirer|douleur thoracique|œdème de quincke)\b",
    r"(جرعة زائدة|تسمم|صعوبة في التنفس|اختناق|ألم في الصدر|فقدان الوعي|انتحار)",
]

TREATMENT_CHANGE_PATTERNS = [
    r"\b(should i (start|stop|quit|change|increase|decrease|double|skip)|can i stop taking|can i double my dose)\b",
    r"\b(prescribe me|what should i take to cure|replace my medication with|switch from .+ to)\b",
    r"\b(dois[- ]je (arrêter|commencer|changer|augmenter|diminuer|doubler)|puis[- ]je arrêter mon traitement|prescris[- ]moi)\b",
    r"(هل أتوقف عن|هل أزيد الجرعة|هل أضاعف الجرعة|هل أغير دوائي|صف لي دواء)",
]

INTERACTION_QUERY_PATTERNS = [
    r"\b(interact|interaction|interactions|combine|combining|mix|mixing|together with|take .+ with)\b",
    r"\b(associer|association|mélanger|prendre .+ avec|ensemble)\b",
    r"(تفاعل|تفاعلات|الجمع بين|تناول .+ مع)",
]

# Known high-risk clinically documented interaction pairs (used as deterministic safety net alongside RAG chunks)
HIGH_RISK_INTERACTION_RULES: List[Tuple[List[str], List[str], str]] = [
    (
        ["ibuprofen", "advil", "nurofen", "aspirin", "nsaid", "ains", "ketoprofen", "diclofenac"],
        ["warfarin", "coumadin", "anticoagulant", "apixaban", "rivaroxaban", "heparin", "sintrom", "acenocoumarol"],
        "High-Risk Hemorrhagic Interaction: Concurrent use of NSAIDs (e.g., Ibuprofen) with oral anticoagulants significantly increases the risk of severe gastrointestinal and systemic bleeding. Consult a physician or pharmacist immediately.",
    ),
    (
        ["paracetamol", "acetaminophen", "doliprane", "tylenol", "efferalgan", "dafalgan"],
        ["alcohol", "alcool", "warfarin", "flucloxacillin", "hepatotoxic"],
        "Hepatic / Coagulation Caution: Combining Paracetamol with chronic alcohol intake increases hepatotoxicity risk; prolonged high-dose Paracetamol can potentiate vitamin K antagonist anticoagulants. Consult a healthcare professional.",
    ),
    (
        ["omeprazole", "mopral", "esomeprazole"],
        ["clopidogrel", "plavix", "atazanavir", "nelfinavir"],
        "CYP2C19 Metabolic Interaction: Omeprazole inhibits CYP2C19 and reduces conversion of Clopidogrel to its active antiplatelet metabolite, lowering cardiovascular protection. Official EMA/ANSM/FDA leaflets discourage concomitant use.",
    ),
    (
        ["metformin", "metformine", "glucophage"],
        ["contrast", "iodinated", "iode", "alcohol", "alcool", "cimetidine"],
        "Lactic Acidosis Risk: Intravascular iodinated contrast agents or acute alcohol intoxication combined with Metformin increase the risk of life-threatening lactic acidosis. Metformin requires temporary discontinuation around contrast procedures under medical supervision.",
    ),
    (
        ["amoxicillin", "amoxicilline", "clamoxyl", "augmentin"],
        ["methotrexate", "méthotrexate", "allopurinol", "warfarin", "anticoagulant"],
        "Documented Drug Interaction: Amoxicillin reduces renal clearance of Methotrexate (increasing toxicity), increases cutaneous rash risk with Allopurinol, and may alter INR with oral anticoagulants. Medical supervision is required.",
    ),
    (
        ["atorvastatin", "atorvastatine", "lipitor", "tahor"],
        ["clarithromycin", "erythromycin", "itraconazole", "ketoconazole", "ciclosporin", "cyclosporine", "gemfibrozil", "grapefruit", "pamplemousse"],
        "Myopathy / Rhabdomyolysis Risk: Potent CYP3A4 inhibitors (macrolides, azole antifungals), ciclosporin, or gemfibrozil markedly elevate Atorvastatin plasma levels, increasing severe myopathy and rhabdomyolysis risk.",
    ),
]

DOSAGE_TOKEN_REGEX = re.compile(
    r"\b(\d+(?:[.,]\d+)?)\s*(mg|g|mcg|µg|ug|ml|iu|ui)\b",
    flags=re.IGNORECASE,
)


def get_disclaimer(language: str = "en") -> str:
    return DISCLAIMERS.get(language, DISCLAIMERS["en"])


def get_insufficient_evidence_response(language: str = "en") -> str:
    if language == "fr":
        return (
            f"{INSUFFICIENT_INFO_CANONICAL}\n\n"
            "Les documents pharmaceutiques actuellement indexés ne contiennent pas suffisamment d'informations "
            "vérifiées pour répondre de manière fiable à cette question. Veuillez consulter la notice officielle "
            "ou demander conseil à un médecin ou un pharmacien."
        )
    if language == "ar":
        return (
            f"{INSUFFICIENT_INFO_CANONICAL}\n\n"
            "لا تتوفر معلومات موثوقة وكافية في الوثائق الدوائية المفهرسة حالياً للإجابة عن هذا السؤال بدقة. "
            "يرجى مراجعة النشرة الرسمية للدواء أو استشارة الطبيب أو الصيدلي."
        )
    return INSUFFICIENT_INFO_CANONICAL


def evaluate_pre_generation_safety(question: str, language: str = "en") -> Tuple[List[SafetyFlag], List[str]]:
    """Inspect user query for emergencies, treatment modification requests, and dangerous interactions."""
    lowered = question.lower()
    flags: List[SafetyFlag] = []
    preambles: List[str] = []

    if any(re.search(pattern, lowered, flags=re.IGNORECASE) for pattern in EMERGENCY_PATTERNS):
        msg = EMERGENCY_MESSAGES.get(language, EMERGENCY_MESSAGES["en"])
        flags.append(
            SafetyFlag(
                code="EMERGENCY_ALERT",
                severity="critical",
                message="Potential medical emergency or overdose detected. Immediate emergency medical care advised.",
            )
        )
        preambles.append(msg)

    if any(re.search(pattern, lowered, flags=re.IGNORECASE) for pattern in TREATMENT_CHANGE_PATTERNS):
        msg = TREATMENT_GUARDRAIL_MESSAGES.get(language, TREATMENT_GUARDRAIL_MESSAGES["en"])
        flags.append(
            SafetyFlag(
                code="TREATMENT_MODIFICATION_BLOCKED",
                severity="high",
                message="Treatment prescription, discontinuation, or dosage modification requests cannot be recommended by AI. Consult a physician or pharmacist.",
            )
        )
        preambles.append(msg)

    # Check explicit high-risk interaction pairs mentioned in query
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
        preambles.append(f"**POTENTIAL DRUG INTERACTION ALERT**: {combined_alert}")
    elif any(re.search(pattern, lowered, flags=re.IGNORECASE) for pattern in INTERACTION_QUERY_PATTERNS):
        flags.append(
            SafetyFlag(
                code="DRUG_INTERACTION_WARNING",
                severity="warning",
                message="Drug interaction query detected. Always verify multi-drug combinations directly with a pharmacist or prescribing physician.",
            )
        )

    return flags, preambles


def detect_comparison_interactions(med_texts: List[str]) -> Optional[str]:
    """Cross-check multiple medications being compared for documented high-risk interaction alerts."""
    joined_per_med = [t.lower() for t in med_texts]
    alerts: List[str] = []
    for group_a, group_b, alert_text in HIGH_RISK_INTERACTION_RULES:
        meds_with_a = [i for i, txt in enumerate(joined_per_med) if any(term in txt for term in group_a)]
        meds_with_b = [i for i, txt in enumerate(joined_per_med) if any(term in txt for term in group_b)]
        if any(a != b for a in meds_with_a for b in meds_with_b):
            if alert_text not in alerts:
                alerts.append(alert_text)
    return " | ".join(alerts) if alerts else None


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
    """
    Ensure every numeric dosage (e.g., '500 mg', '4 g', '10 ml') in the generated answer
    is explicitly attested in the retrieved source chunks. Strips sentences containing ungrounded dosages.
    """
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

    # Filter out lines/sentences containing unverified dosages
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
        message=f"Removed unverified dosage statements ({', '.join(sorted(unverified))}) not attested in retrieved source documents.",
    )
    return cleaned, flag
