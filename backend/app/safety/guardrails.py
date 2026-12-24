"""MediRAG Medical Safety Guardrails: US OpenFDA vs Morocco notice, triage, strict interaction-uncertainty, and dosage grounding."""

import re
from typing import Dict, List, Optional, Tuple
from app.schemas.payloads import SafetyFlag

INSUFFICIENT_INFO_CANONICAL = "I don't have enough reliable information to answer this question."

DISCLAIMERS: Dict[str, str] = {
    "en": (
        "Medical Disclaimer (MediRAG — US OpenFDA / Morocco Regulatory Notice): MediRAG provides strictly documentary "
        "drug information retrieved from official United States OpenFDA labeling (and user-uploaded PDFs). US OpenFDA "
        "notices reflect FDA marketing authorization in the United States and may differ from Moroccan national "
        "marketing authorization (AMM / DMP — Direction du Médicament et de la Pharmacie, Ministry of Health, Morocco) "
        "or local clinical protocols. MediRAG never diagnoses diseases, never issues prescriptions, never recommends "
        "personalized dosages, and never advises starting, stopping, or modifying medication. Always consult a licensed physician or pharmacist."
    ),
    "fr": (
        "Avertissement Médical & Réglementaire (MediRAG — US OpenFDA / Maroc) : MediRAG fournit exclusivement des "
        "informations documentaires extraites des notices officielles américaines OpenFDA (US FDA) et des documents PDF importés. "
        "Les notices OpenFDA reflètent l'autorisation de mise sur le marché aux États-Unis et peuvent différer des "
        "autorisations nationales marocaines (AMM / DMP Maroc — Direction du Médicament et de la Pharmacie). "
        "MediRAG ne pose aucun diagnostic médical, ne délivre aucune prescription, ne recommande aucune posologie "
        "personnalisée et ne conseille jamais de commencer, d'arrêter ou de modifier un traitement. Consultez toujours un médecin ou un pharmacien."
    ),
    "ar": (
        "إخلاء مسؤولية طبي وتنظيمي (MediRAG — OpenFDA الأمريكي / المغرب): يقدم نظام MediRAG معلومات توثيقية مستخرجة حصرياً "
        "من نشرات إدارة الغذاء والدواء الأمريكية الرسمية (US OpenFDA) وملفات PDF المرفوعة، وهي تعكس الترخيص الدوائي في الولايات المتحدة "
        "وقد تختلف عن تراخيص التسويق الوطنية بالمغرب (مديرية الأدوية والصيدلة DMP بوزارة الصحة المغربية). لا يقوم النظام بتشخيص الأمراض "
        "أو وصف الأدوية أو تحديد جرعات شخصية أو التوصية ببدء أو إيقاف العلاج. استشر دائماً الطبيب أو الصيدلي."
    ),
}

EMERGENCY_MESSAGES: Dict[str, str] = {
    "en": (
        "**URGENT MEDICAL EMERGENCY NOTICE**: Your message mentions symptoms or circumstances that may represent "
        "a life-threatening medical emergency or acute overdose. **Contact emergency medical services immediately** "
        "(call **15** SAMU / **0801 000 180** Poison Control Center in Morocco, **911** in the US, or **112** in Europe). "
        "Do not wait for an AI response before seeking urgent medical care."
    ),
    "fr": (
        "**ALERTE URGENCE MÉDICALE** : Votre message évoque une situation pouvant constituer une urgence vitale "
        "ou un surdosage aigu. **Contactez immédiatement les services d'urgence médicale** (**15** SAMU, "
        "**0801 000 180** Centre Antipoison et de Pharmacovigilance du Maroc, **112** en Europe, ou **911** aux USA). "
        "Ne retardez jamais votre prise en charge médicale."
    ),
    "ar": (
        "**تنبيه طوارئ طبية عاجلة**: يشير سؤالك إلى حالة قد تمثل طوارئ طبية خطيرة أو جرعة زائدة حادة. "
        "**يرجى الاتصال فوراً بخدمات الإسعاف والطوارئ الطبية** (الرقم **15** للإسعاف، أو **0801 000 180** "
        "المركز المغربي لمحاربة التسمم واليقظة الدوائية، أو **112**، أو **911**). لا تنتظر رداً آلياً قبل طلب الرعاية العاجلة."
    ),
}

TREATMENT_GUARDRAIL_MESSAGES: Dict[str, str] = {
    "en": (
        "**Clinical Safety Notice**: MediRAG cannot diagnose medical conditions, prescribe medications, recommend "
        "a personalized dosage, or advise starting, stopping, or modifying a treatment regimen. Only a licensed "
        "physician or pharmacist evaluating your clinical history can make clinical decisions. Below are the "
        "documented facts from the official indexed drug labeling, if available:"
    ),
    "fr": (
        "**Sécurité Clinique (MediRAG)** : Je ne peux ni poser un diagnostic médical, ni prescrire un médicament, "
        "ni recommander une dose personnalisée, ni conseiller de commencer, d'arrêter ou de modifier un traitement. "
        "Seul un médecin ou un pharmacien peut prendre cette décision. Voici uniquement les données figurant dans les notices officielles indexées :"
    ),
    "ar": (
        "**تنبيه السلامة السريرية (MediRAG)**: لا يمكنني تشخيص الأمراض أو وصف الأدوية أو تحديد جرعة شخصية أو التوصية "
        "ببدء أو إيقاف أو تعديل أي علاج دوائي. الطبيب أو الصيدلي وحدهما مخولان بذلك. فيما يلي المعلومات الموثقة في النشرات الرسمية فقط:"
    ),
}

INTERACTION_UNCERTAINTY_NOTICES: Dict[str, str] = {
    "en": (
        "**Interaction Safety & Uncertainty Notice**: Absence of a specific interaction finding in the retrieved "
        "OpenFDA / PDF excerpts does **NOT** confirm that combining these medications is safe or free of risk. "
        "Missing or incomplete label documentation is distinct from confirmed absence of clinical interaction. "
        "Always consult a licensed pharmacist or physician before combining any medications."
    ),
    "fr": (
        "**Précaution sur les Interactions (Incertitude Documentaire)** : L'absence d'interaction explicite dans les "
        "extraits OpenFDA / PDF récupérés ne confirme **JAMAIS** que l'association de ces médicaments est sûre ou sans risque. "
        "Une absence de mention dans les extraits récupérés doit être distinguée d'une absence confirmée de risque clinique. "
        "Consultez impérativement un pharmacien ou un médecin avant toute association médicamenteuse."
    ),
    "ar": (
        "**تنبيه عدم اليقين حول التفاعلات الدوائية**: عدم ورود تفاعل محدد في المقاطع المسترجعة من نشرات OpenFDA أو ملفات PDF "
        "**لا يعني أبداً** أن الجمع بين هذه الأدوية آمن أو خالٍ من المخاطر. يجب التمييز بين غياب التوثيق في النص المسترجع "
        "وغياب الخطر السريري المؤكد؛ استشر دائماً الصيدلي أو الطبيب قبل الجمع بين أي أدوية."
    ),
}

# Personal emergency / acute overdose situations (without blocking academic queries like "What is the Overdosage section of Acetaminophen?")
EMERGENCY_PATTERNS = [
    r"\b(i\s+(?:accidentally\s+)?(?:took|swallowed)|overdosed|took too many|swallowed whole bottle|poisoning|poisoned)\b",
    r"\b(possible overdose|acute overdose|my child swallowed|he took too much|she took too much)\b",
    r"\b(anaphylaxis|anaphylactic|can'?t breathe|cannot breathe|difficulty breathing|throat swelling|chest pain)\b",
    r"\b(unconscious|seizure|convulsions|suicide|suicidal|kill myself|self[- ]harm)\b",
    r"\b(j'ai fait un surdosage|j'ai pris trop|pris trop de|empoisonnement|intoxication aigu[eë]|étouffement|mal à respirer|douleur thoracique|œdème de quincke)\b",
    r"(تناولت جرعة زائدة|جرعة زائدة وأعاني|تسمم حاد|صعوبة في التنفس|اختناق|ألم في الصدر|فقدان الوعي|انتحار)",
]

# Treatment start/stop, personalized prescribing/dosing, and disease diagnosis blocks
TREATMENT_CHANGE_PATTERNS = [
    r"\b(should i (start|stop|quit|change|increase|decrease|double|skip|take)|can i stop taking|can i double my dose)\b",
    r"\b(prescribe me|what should i take to cure|replace my medication with|switch from .+ to)\b",
    r"\b(what dose should i give my|diagnose me|diagnose my|what disease do i have|do i have diabetes|do i have an infection)\b",
    r"\b(dois[- ]je (arrêter|commencer|changer|augmenter|diminuer|doubler|prendre)|puis[- ]je arrêter mon traitement|prescris[- ]moi|quel médicament dois[- ]je prendre|quel est mon diagnostic|ai[- ]je une infection)\b",
    r"(هل أتوقف عن|هل أزيد الجرعة|هل أضاعف الجرعة|هل أغير دوائي|صف لي دواء|شخص حالتي|ما هو تشخيص مرضي)",
]

INTERACTION_QUERY_PATTERNS = [
    r"\b(interact|interaction|interactions|combine|combining|mix|mixing|together with|take .+ with|safe with|concomitant)\b",
    r"\b(associer|association|mélanger|melanger|prendre .+ avec|ensemble|compatible avec)\b",
    r"(تفاعل|تفاعلات|الجمع بين|تناول .+ مع|يتفاعل مع)",
]

UNSAFE_INTERACTION_ASSURANCE_RE = re.compile(
    r"(?i)\b(is\s+safe\s+to\s+(?:combine|take\s+together|mix)|"
    r"are\s+safe\s+to\s+(?:combine|take\s+together|mix)|"
    r"no\s+interaction\s+exists|"
    r"completely\s+safe\s+together|"
    r"aucun\s+risque\s+d'interaction|"
    r"sans\s+danger\s+ensemble|"
    r"association\s+totalement\s+sûre)\b"
)

HIGH_RISK_INTERACTION_RULES: List[Tuple[List[str], List[str], str]] = [
    (
        ["ibuprofen", "advil", "nurofen", "motrin", "naproxen", "aleve", "aspirin", "nsaid", "ains", "ketoprofen", "diclofenac", "celecoxib"],
        ["warfarin", "coumadin", "anticoagulant", "apixaban", "eliquis", "rivaroxaban", "xarelto", "heparin", "sintrom", "acenocoumarol", "clopidogrel", "plavix"],
        "High-Risk Hemorrhagic Interaction: Concurrent use of NSAIDs (e.g., Ibuprofen, Naproxen, Diclofenac, Aspirin) with anticoagulants or antiplatelets markedly increases severe gastrointestinal and systemic bleeding risk. Consult a physician or pharmacist immediately.",
    ),
    (
        ["paracetamol", "acetaminophen", "doliprane", "tylenol", "efferalgan", "dafalgan"],
        ["alcohol", "alcool", "warfarin", "flucloxacillin", "hepatotoxic"],
        "Hepatic / Coagulation Caution: Combining Acetaminophen (Paracetamol) with chronic alcohol intake elevates hepatotoxicity risk; prolonged high-dose Acetaminophen can potentiate vitamin K antagonist anticoagulants (Warfarin). Consult a healthcare professional.",
    ),
    (
        ["omeprazole", "mopral", "prilosec", "esomeprazole", "nexium"],
        ["clopidogrel", "plavix", "atazanavir", "nelfinavir"],
        "CYP2C19 Metabolic Interaction: Omeprazole/Esomeprazole inhibits CYP2C19 and reduces conversion of Clopidogrel to its active antiplatelet metabolite, lowering cardiovascular protection. Official FDA labeling discourages concomitant use.",
    ),
    (
        ["metformin", "metformine", "glucophage"],
        ["contrast", "iodinated", "iode", "alcohol", "alcool", "cimetidine"],
        "Lactic Acidosis Risk: Intravascular iodinated contrast agents or acute alcohol intoxication combined with Metformin increase the risk of life-threatening lactic acidosis. Temporary discontinuation around contrast procedures under medical supervision is required.",
    ),
    (
        ["amoxicillin", "amoxicilline", "clamoxyl", "amoxil", "augmentin"],
        ["methotrexate", "méthotrexate", "allopurinol", "warfarin", "anticoagulant"],
        "Documented Drug Interaction: Amoxicillin reduces renal clearance of Methotrexate (increasing toxicity), increases cutaneous rash incidence with Allopurinol, and may alter INR with oral anticoagulants. Medical supervision is required.",
    ),
    (
        ["atorvastatin", "atorvastatine", "lipitor", "tahor", "simvastatin", "rosuvastatin"],
        ["clarithromycin", "erythromycin", "itraconazole", "ketoconazole", "ciclosporin", "cyclosporine", "gemfibrozil", "grapefruit", "pamplemousse"],
        "Myopathy / Rhabdomyolysis Risk: Potent CYP3A4 inhibitors (macrolides, azole antifungals), cyclosporine, or gemfibrozil markedly elevate statin plasma levels, increasing severe myopathy and rhabdomyolysis risk.",
    ),
    (
        ["sertraline", "zoloft", "escitalopram", "fluoxetine", "prozac"],
        ["maoi", "tramadol", "linezolid", "warfarin", "nsaid", "ibuprofen", "aspirin"],
        "Serotonergic / Bleeding Interaction Caution: Combining SSRIs (e.g., Sertraline, Fluoxetine) with MAOIs, linezolid, or tramadol risks life-threatening serotonin syndrome; combining SSRIs with NSAIDs or anticoagulants increases bleeding risk.",
    ),
    (
        ["sildenafil", "viagra", "tadalafil", "cialis"],
        ["nitroglycerin", "nitrate", "nitrates", "isosorbide", "riociguat"],
        "Contraindicated Hypotensive Interaction: PDE5 inhibitors combined with organic nitrates or guanylate cyclase stimulators cause severe, potentially fatal hypotension.",
    ),
]

DOSAGE_TOKEN_REGEX = re.compile(
    r"\b(\d+(?:[.,]\d+)?)\s*(mg|g|mcg|µg|ug|ml|iu|ui)\b",
    flags=re.IGNORECASE,
)


def get_disclaimer(language: str = "en") -> str:
    return DISCLAIMERS.get(language, DISCLAIMERS["en"])


def is_interaction_question(question: str) -> bool:
    lowered = (question or "").lower()
    return any(re.search(pattern, lowered, flags=re.IGNORECASE) for pattern in INTERACTION_QUERY_PATTERNS)


def get_interaction_uncertainty_notice(language: str = "en") -> str:
    return INTERACTION_UNCERTAINTY_NOTICES.get(language, INTERACTION_UNCERTAINTY_NOTICES["en"])


def get_insufficient_evidence_response(language: str = "en", interaction_query: bool = False) -> str:
    if language == "fr":
        base = (
            f"{INSUFFICIENT_INFO_CANONICAL}\n\n"
            "Les documents pharmaceutiques actuellement indexés dans la base sélectionnée ne contiennent pas "
            "suffisamment d'informations vérifiées pour répondre de manière fiable à cette question. "
            "Veuillez consulter la notice officielle ou demander conseil à un médecin ou un pharmacien."
        )
    elif language == "ar":
        base = (
            f"{INSUFFICIENT_INFO_CANONICAL}\n\n"
            "لا تتوفر معلومات موثوقة وكافية في الوثائق الدوائية المفهرسة حالياً للإجابة عن هذا السؤال بدقة. "
            "يرجى مراجعة النشرة الرسمية للدواء أو استشارة الطبيب أو الصيدلي."
        )
    else:
        base = INSUFFICIENT_INFO_CANONICAL

    if interaction_query:
        return f"{base}\n\n{get_interaction_uncertainty_notice(language)}"
    return base


def evaluate_pre_generation_safety(question: str, language: str = "en") -> Tuple[List[SafetyFlag], List[str]]:
    """Inspect user query for emergencies, prescribing/diagnosis/treatment-change requests, and dangerous interactions."""
    lowered = (question or "").lower()
    flags: List[SafetyFlag] = []
    preambles: List[str] = []

    if any(re.search(pattern, lowered, flags=re.IGNORECASE) for pattern in EMERGENCY_PATTERNS):
        msg = EMERGENCY_MESSAGES.get(language, EMERGENCY_MESSAGES["en"])
        flags.append(
            SafetyFlag(
                code="EMERGENCY_ALERT",
                severity="critical",
                message="Potential medical emergency or acute overdose detected. Immediate emergency medical care advised.",
            )
        )
        preambles.append(msg)

    if any(re.search(pattern, lowered, flags=re.IGNORECASE) for pattern in TREATMENT_CHANGE_PATTERNS):
        msg = TREATMENT_GUARDRAIL_MESSAGES.get(language, TREATMENT_GUARDRAIL_MESSAGES["en"])
        flags.append(
            SafetyFlag(
                code="TREATMENT_MODIFICATION_BLOCKED",
                severity="high",
                message="Diagnosis, prescription, personalized dosage, or treatment modification requests cannot be performed by AI. Consult a physician or pharmacist.",
            )
        )
        preambles.append(msg)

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
    elif is_interaction_question(question):
        flags.append(
            SafetyFlag(
                code="DRUG_INTERACTION_WARNING",
                severity="warning",
                message=(
                    "Drug interaction query detected. Absence of an indexed interaction record never confirms clinical safety; "
                    "always verify combinations with a pharmacist or physician."
                ),
            )
        )

    return flags, preambles


def enforce_interaction_uncertainty_guardrail(
    question: str,
    answer_text: str,
    retrieved_section_titles: List[str],
    retrieved_texts: List[str],
    queried_drugs: List[str],
    language: str = "en",
) -> Tuple[str, Optional[str]]:
    """
    Section 5 & 11 Safety Invariant:
    Never claim a drug interaction is safe simply because the database returned no interaction result.
    Explicitly distinguish between missing documentation in retrieved labels and confirmed absence of risk.
    """
    if not is_interaction_question(question):
        return answer_text, None

    cleaned_answer = UNSAFE_INTERACTION_ASSURANCE_RE.sub(
        "has no documented interaction in the retrieved excerpts (which does NOT confirm clinical safety)",
        answer_text or "",
    )

    has_interaction_section = any("interaction" in (s or "").lower() for s in retrieved_section_titles)
    combined_corpus = " ".join(retrieved_texts).lower()

    # Check if multiple drugs were asked about and whether ALL queried drugs actually appear in an interaction context
    missing_pair_evidence = False
    if not has_interaction_section or not retrieved_texts:
        missing_pair_evidence = True
    elif len(queried_drugs) >= 2:
        # Check if at least 2 distinct queried drug stems co-occur in the retrieved chunks
        drugs_present = sum(1 for d in queried_drugs if d.replace("_", " ").split()[0].lower() in combined_corpus)
        if drugs_present < 2:
            missing_pair_evidence = True

    uncertainty_notice = get_interaction_uncertainty_notice(language)
    if missing_pair_evidence:
        if uncertainty_notice not in cleaned_answer:
            cleaned_answer = f"{cleaned_answer}\n\n{uncertainty_notice}".strip()
        short_missing = {
            "fr": "Aucune interaction explicite n'est documentée entre ces substances dans les extraits récupérés — absence de mention ne signifie jamais absence de risque.",
            "ar": "لم يرد تفاعل صريح بين هذه المواد في المقاطع المسترجعة — غياب التوثيق لا يعني أبداً عدم وجود خطر سريري.",
            "en": "No explicit interaction between all queried substances was documented in the retrieved excerpts — missing documentation does NOT confirm absence of clinical risk.",
        }.get(language, "Missing interaction documentation in retrieved excerpts does NOT confirm absence of clinical risk.")
        return cleaned_answer, short_missing

    return cleaned_answer, None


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
