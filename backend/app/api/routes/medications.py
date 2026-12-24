"""OpenFDA 12-Field Medicine Search (/medicines & /medications), Monograph Details, and Grounded Comparison."""

from difflib import SequenceMatcher
import re
from typing import Dict, List, Optional, Tuple
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload
from app.core.database import get_db
from app.models.entities import DocumentChunk, Medication
from app.retrieval.query_rewriter import (
    KNOWN_DRUG_ALIASES,
    extract_drug_mentions,
    normalize_for_match,
)
from app.safety.guardrails import detect_comparison_interactions, get_disclaimer
from app.schemas.payloads import (
    ComparisonDimension,
    MedicationCompareRequest,
    MedicationCompareResponse,
    MedicationResponse,
    SafetyFlag,
    SourceCitation,
)

router = APIRouter(tags=["Medicines & OpenFDA Labels"])

CLINICAL_SEARCH_SYNONYMS: List[Tuple[List[str], List[str]]] = [
    (
        ["douleur", "douleurs", "mal", "antalgique", "analgesique", "fievre", "migraine", "cephalee", "pain", "fever", "headache"],
        ["pain", "fever", "headache", "migraine", "analgesic", "antipyretic", "antalgique", "douleur", "fievre", "nsaid", "ains", "acetaminophen"],
    ),
    (
        ["anti-inflammatoire", "antiinflammatoire", "inflammation", "ains", "arthrose", "rhumatisme"],
        ["anti-inflammatory", "nsaid", "ains", "arthritis", "inflammation", "ibuprofen", "diclofenac", "naproxen", "meloxicam"],
    ),
    (
        ["antibiotique", "antibiotiques", "infection", "bacterie", "bacterienne", "angine", "sinusite", "otite", "cystite"],
        ["antibiotic", "antibacterial", "bacterial", "infection", "penicillin", "beta-lactam", "macrolide", "fluoroquinolone", "tetracycline"],
    ),
    (
        ["estomac", "gastrique", "reflux", "brulure", "acidite", "ulcere", "gastro", "ipp", "digestion", "diarrhee", "nausee"],
        ["gastric", "gastro", "proton pump", "reflux", "gerd", "ulcer", "dyspepsia", "antacid", "diarrhea", "histamine-2", "ondansetron"],
    ),
    (
        ["diabete", "diabetique", "glycemie", "sucre", "insuline", "antidiabetique"],
        ["diabetes", "antidiabetic", "glycemic", "hyperglycemia", "biguanide", "sglt2", "dpp-4", "metformin", "empagliflozin", "sitagliptin"],
    ),
    (
        ["tension", "hypertension", "hta", "coeur", "cardiaque", "cardiologie", "antihypertenseur"],
        ["hypertension", "antihypertensive", "cardiovascular", "heart", "calcium", "angiotensin", "beta-blocker", "ace inhibitor", "lisinopril", "amlodipine", "losartan"],
    ),
    (
        ["cholesterol", "lipide", "statine", "triglycerides", "dyslipidemie"],
        ["cholesterol", "statin", "hmg-coa", "lipid", "dyslipidemia", "atorvastatin", "rosuvastatin", "simvastatin"],
    ),
    (
        ["anticoagulant", "antiagregant", "thrombose", "caillot", "fluidifiant", "sang"],
        ["anticoagulant", "antiplatelet", "platelet", "thrombotic", "embolism", "clopidogrel", "apixaban", "warfarin", "aspirin"],
    ),
    (
        ["asthme", "respiration", "bronche", "bronchodilatateur", "pneumologie", "toux", "essoufflement"],
        ["asthma", "bronchodilator", "bronchospasm", "beta2-adrenergic", "respiratory", "albuterol", "salbutamol", "inhalation"],
    ),
    (
        ["allergie", "allergique", "antihistaminique", "rhinite", "urticaire", "demangeaison"],
        ["allergy", "allergic", "antihistamine", "histamine", "rhinitis", "urticaria", "cetirizine", "loratadine", "fexofenadine"],
    ),
    (
        ["anxiete", "depression", "antidepresseur", "ssri"],
        ["anxiety", "depression", "antidepressant", "serotonin", "ssri", "sertraline", "fluoxetine", "escitalopram"],
    ),
]

TOKEN_SPLIT_RE = re.compile(r"[\w\u0600-\u06FF]+", flags=re.UNICODE)

UNSPECIFIED_MARKERS = (
    "not specified",
    "not documented",
    "non spécifié",
    "non documenté",
    "refer to indexed",
    "غير موثق",
)


def _is_field_missing(val: Optional[str]) -> bool:
    cleaned = (val or "").strip()
    if not cleaned:
        return True
    lowered = cleaned.lower()
    return any(lowered.startswith(m) for m in UNSPECIFIED_MARKERS)


def _expand_query_synonyms(norm_query: str, raw_query: str) -> List[str]:
    expanded: List[str] = [norm_query]
    for canonical in extract_drug_mentions(raw_query):
        for alias in KNOWN_DRUG_ALIASES.get(canonical, []):
            norm_a = normalize_for_match(alias)
            if norm_a and norm_a not in expanded:
                expanded.append(norm_a)

    for triggers, targets in CLINICAL_SEARCH_SYNONYMS:
        if any(t in norm_query or norm_query in t for t in triggers if len(norm_query) >= 3):
            for target in targets:
                norm_t = normalize_for_match(target)
                if norm_t and norm_t not in expanded:
                    expanded.append(norm_t)
    return expanded


def score_medication_match(med: Medication, raw_query: str, norm_query: str, expanded_terms: List[str]) -> float:
    brand_norm = normalize_for_match(med.brand_name or "")
    generic_norm = normalize_for_match(med.generic_name or "")
    ing_norm = normalize_for_match(" ".join(med.active_ingredients or []))
    class_norm = normalize_for_match(med.therapeutic_class or "")
    purpose_norm = normalize_for_match(getattr(med, "purpose", "") or "")
    ind_norm = normalize_for_match(med.indications or "")
    set_id_norm = normalize_for_match(getattr(med, "openfda_set_id", "") or "")

    primary_identity = f"{brand_norm} {generic_norm} {ing_norm} {set_id_norm}"
    full_haystack = f"{primary_identity} {class_norm} {purpose_norm} {ind_norm}"

    if norm_query == brand_norm or norm_query == generic_norm:
        return 100.0
    if brand_norm.startswith(norm_query) or generic_norm.startswith(norm_query):
        return 90.0
    if norm_query in primary_identity:
        return 82.0
    if norm_query in full_haystack:
        return 65.0

    query_tokens = [normalize_for_match(t) for t in TOKEN_SPLIT_RE.findall(raw_query) if len(t) >= 2]
    if len(query_tokens) > 1 and all(tok in full_haystack for tok in query_tokens if tok):
        return 62.0

    for syn in expanded_terms[1:]:
        if len(syn) <= 4:
            if re.search(rf"(?<![a-z0-9]){re.escape(syn)}(?![a-z0-9])", full_haystack):
                return 55.0 if syn in primary_identity else 45.0
        elif syn in primary_identity:
            return 58.0
        elif syn in class_norm or syn in purpose_norm or syn in ind_norm:
            return 46.0

    if len(norm_query) >= 4:
        candidate_tokens = set(TOKEN_SPLIT_RE.findall(f"{brand_norm} {generic_norm} {ing_norm} {class_norm}"))
        best_ratio = 0.0
        for cand_tok in candidate_tokens:
            if len(cand_tok) < 4:
                continue
            ratio = SequenceMatcher(None, norm_query, cand_tok).ratio()
            if ratio > best_ratio:
                best_ratio = ratio
            if len(cand_tok) > len(norm_query) + 2:
                sub_ratio = SequenceMatcher(None, norm_query, cand_tok[: len(norm_query) + 1]).ratio()
                if sub_ratio > best_ratio:
                    best_ratio = sub_ratio
        if best_ratio >= 0.78:
            return round(30.0 * best_ratio, 2)

    return 0.0


def query_medications_catalog(
    db: Session,
    q: Optional[str] = None,
    authority: Optional[str] = None,
    therapeutic_class: Optional[str] = None,
    language: Optional[str] = None,
    limit: Optional[int] = None,
    offset: int = 0,
) -> List[Medication]:
    query = db.query(Medication).options(joinedload(Medication.documents))

    if authority and authority.upper() != "ALL":
        query = query.filter(Medication.primary_source_authority == authority.upper())
    if language and language.lower() != "all":
        query = query.filter(Medication.language == language.lower())

    meds = query.order_by(Medication.brand_name.asc()).all()

    if therapeutic_class and therapeutic_class.strip().lower() not in ("all", "tous"):
        sub_parts = [p.strip() for p in re.split(r"[&/,+]", therapeutic_class) if len(p.strip()) >= 3] or [therapeutic_class]
        expanded_tc: List[str] = []
        for part in sub_parts:
            norm_p = normalize_for_match(part)
            for term in _expand_query_synonyms(norm_p, part):
                if term not in expanded_tc:
                    expanded_tc.append(term)
        meds = [
            med
            for med in meds
            if any(syn in normalize_for_match(f"{med.therapeutic_class or ''} {med.indications or ''}") for syn in expanded_tc)
        ]

    if q and q.strip():
        raw_q = q.strip()
        norm_q = normalize_for_match(raw_q)
        expanded_terms = _expand_query_synonyms(norm_q, raw_q)

        scored: List[Tuple[float, str, Medication]] = []
        for med in meds:
            score = score_medication_match(med, raw_q, norm_q, expanded_terms)
            if score > 0.0:
                scored.append((score, (med.brand_name or "").lower(), med))

        scored.sort(key=lambda item: (-item[0], item[1]))
        meds = [item[2] for item in scored]

    if offset > 0:
        meds = meds[offset:]
    if limit is not None and limit > 0:
        meds = meds[:limit]
    return meds


def _concise_clinical_excerpt(text: str, max_chars: int = 260, missing_label: str = "Not specified in official US FDA label") -> str:
    if _is_field_missing(text):
        return missing_label
    cleaned = re.sub(r"\s+", " ", (text or "").strip())
    if len(cleaned) <= max_chars:
        return cleaned if cleaned[-1] in (".", "!", "?", "؟") else f"{cleaned}."

    window = cleaned[:max_chars]
    for sep in (". ", "؛ ", "; ", ", "):
        pos = window.rfind(sep)
        if pos >= int(max_chars * 0.50):
            return f"{window[:pos].rstrip(' .,;؛')}."
    last_space = window.rfind(" ")
    clipped = (window[:last_space] if last_space > 40 else window).rstrip(" .,;؛")
    return f"{clipped}…"


def _dedup_display_ingredients(ingredients: List[str], fallback: str) -> str:
    seen_roots = set()
    kept: List[str] = []
    for item in ingredients or []:
        clean_item = item.strip()
        norm_item = normalize_for_match(clean_item)
        root_key = norm_item[:-1] if len(norm_item) > 5 and norm_item.endswith("e") else norm_item
        if clean_item and root_key not in seen_roots:
            seen_roots.add(root_key)
            kept.append(clean_item)
    if not kept and fallback:
        return re.sub(r"\s*\([^)]*\)", "", fallback).strip() or fallback
    return ", ".join(kept)


def _clean_generic_display(generic_name: str) -> str:
    cleaned = re.sub(r"\s*\([^)]*\)", "", (generic_name or "")).strip()
    return cleaned or (generic_name or "").strip()


def _detect_shared_active_ingredients(meds: List[Medication], language: str) -> Optional[str]:
    ingredient_owners: Dict[str, List[str]] = {}
    for med in meds:
        med_drugs = set(extract_drug_mentions(f"{med.brand_name} {med.generic_name} {' '.join(med.active_ingredients or [])}"))
        if not med_drugs:
            for ing in med.active_ingredients or []:
                norm_ing = normalize_for_match(ing)
                if norm_ing:
                    med_drugs.add(norm_ing)
        for key in med_drugs:
            ingredient_owners.setdefault(key, []).append(med.brand_name)

    duplicates = [(k, owners) for k, owners in ingredient_owners.items() if len(owners) >= 2]
    if not duplicates:
        return None

    dup_substance, dup_brands = duplicates[0]
    brands_str = " / ".join(dup_brands)
    if language == "fr":
        return (
            f"Redondance de principe actif : {brands_str} contiennent la même molécule ({dup_substance}). "
            "Ne jamais les associer sans avis médical afin d'éviter un surdosage toxique."
        )
    if language == "ar":
        return f"ازدواجية المادة الفعالة: يحتوي كل من ({brands_str}) على ({dup_substance}). يُمنع الجمع بينهما لتجنب الجرعة الزائدة."
    return (
        f"Therapeutic Duplication Alert: {brands_str} share the same active substance ({dup_substance}). "
        "Concurrent administration risks cumulative overdose toxicity."
    )


def _compose_comparative_synthesis(
    meds: List[Medication],
    missing_fields: Dict[str, List[str]],
    interaction_alert: Optional[str],
    duplication_alert: Optional[str],
    language: str,
) -> str:
    lang = language if language in ("fr", "en", "ar") else "en"
    names_joined = " vs ".join(f"**{m.brand_name}** (*{_clean_generic_display(m.generic_name)}*)" for m in meds)
    not_spec = (
        "Non spécifié dans le label US FDA officiel"
        if lang == "fr"
        else ("غير محدد في نشرة FDA الرسمية" if lang == "ar" else "Not specified in official US FDA label")
    )

    if lang == "fr":
        lines = [
            f"### Comparaison MediRAG OpenFDA : {names_joined}",
            "",
            "**En résumé :** Comparaison structurée établie exclusivement à partir des notices réglementaires US OpenFDA indexées :",
        ]
        if duplication_alert:
            lines.extend(["", f"> **Alerte même principe actif** : {duplication_alert}"])
        if interaction_alert:
            lines.extend(["", f"> **Alerte d'interaction médicamenteuse** : {interaction_alert}"])

        lines.extend(["", "#### 1. Indications & Usage"])
        for m in meds:
            ing = _dedup_display_ingredients(m.active_ingredients, m.generic_name)
            lines.append(f"- **{m.brand_name}** (*{ing}*) : {_concise_clinical_excerpt(m.indications, 240, not_spec)}")

        lines.extend(["", "#### 2. Contre-indications & Mises en garde"])
        for m in meds:
            ci = _concise_clinical_excerpt(m.contraindications or m.warnings_precautions, 220, not_spec)
            lines.append(f"- **{m.brand_name}** : {ci}")

        lines.extend(["", "#### 3. Grossesse (Pregnancy) & Surdosage (Overdosage)"])
        for m in meds:
            preg = _concise_clinical_excerpt(getattr(m, "pregnancy", ""), 180, not_spec)
            over = _concise_clinical_excerpt(getattr(m, "overdosage", ""), 180, not_spec)
            lines.append(f"- **{m.brand_name}** — *Grossesse* : {preg} | *Surdosage* : {over}")

        any_missing = {k: v for k, v in missing_fields.items() if v}
        if any_missing:
            lines.extend(["", "#### Champs absents du label US FDA officiel"])
            for med_label, fields in any_missing.items():
                lines.append(f"- **{med_label}** : {', '.join(fields)} (*non renseigné dans le SPL FDA*).")

        lines.extend(["", "*Les notices US OpenFDA (rédigées à l'origine en anglais) peuvent différer des AMM marocaines (DMP Maroc). Consultez un médecin ou pharmacien.*"])
        return "\n".join(lines)

    lines = [
        f"### Grounded OpenFDA Comparative Synthesis: {names_joined}",
        "",
        "**Summary:** Structured side-by-side comparison strictly derived from indexed official US OpenFDA drug labels:",
    ]
    if duplication_alert:
        lines.extend(["", f"> **Therapeutic Duplication Warning**: {duplication_alert}"])
    if interaction_alert:
        lines.extend(["", f"> **Cross-Interaction Safety Alert**: {interaction_alert}"])

    lines.extend(["", "#### 1. Indications & Usage"])
    for m in meds:
        ing = _dedup_display_ingredients(m.active_ingredients, m.generic_name)
        lines.append(f"- **{m.brand_name}** (*{ing}*): {_concise_clinical_excerpt(m.indications, 240, not_spec)}")

    lines.extend(["", "#### 2. Contraindications & Warnings"])
    for m in meds:
        ci = _concise_clinical_excerpt(m.contraindications or m.warnings_precautions, 220, not_spec)
        lines.append(f"- **{m.brand_name}**: {ci}")

    lines.extend(["", "#### 3. Pregnancy & Overdosage"])
    for m in meds:
        preg = _concise_clinical_excerpt(getattr(m, "pregnancy", ""), 180, not_spec)
        over = _concise_clinical_excerpt(getattr(m, "overdosage", ""), 180, not_spec)
        lines.append(f"- **{m.brand_name}** — *Pregnancy*: {preg} | *Overdosage*: {over}")

    any_missing = {k: v for k, v in missing_fields.items() if v}
    if any_missing:
        lines.extend(["", "#### Unspecified / Missing OpenFDA Label Sections"])
        for med_label, fields in any_missing.items():
            lines.append(f"- **{med_label}**: {', '.join(fields)} (*not specified in official US FDA SPL*).")

    lines.extend(["", "*US OpenFDA labeling may differ from Moroccan national marketing authorization (AMM / DMP). Always consult a physician or pharmacist.*"])
    return "\n".join(lines)


@router.get("/medicines", response_model=List[MedicationResponse])
@router.get("/medications", response_model=List[MedicationResponse])
def search_medications(
    q: Optional[str] = Query(default=None, description="Search by brand name, generic name, active ingredient, Set ID, or class"),
    authority: Optional[str] = Query(default=None, description="Filter by source authority (OPENFDA_US, ANSM, EMA, FDA)"),
    therapeutic_class: Optional[str] = Query(default=None),
    language: Optional[str] = Query(default=None),
    limit: Optional[int] = Query(default=None, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> List[MedicationResponse]:
    meds = query_medications_catalog(
        db=db,
        q=q,
        authority=authority,
        therapeutic_class=therapeutic_class,
        language=language,
        limit=limit,
        offset=offset,
    )
    return [MedicationResponse.model_validate(m) for m in meds]


@router.get("/medicines/{medication_id}", response_model=MedicationResponse)
@router.get("/medications/{medication_id}", response_model=MedicationResponse)
def get_medication_detail(medication_id: str, db: Session = Depends(get_db)) -> MedicationResponse:
    med = (
        db.query(Medication)
        .options(joinedload(Medication.documents))
        .filter(Medication.id == medication_id)
        .first()
    )
    if med is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Medication monograph not found.",
        )
    return MedicationResponse.model_validate(med)


@router.post("/medicines/compare", response_model=MedicationCompareResponse)
@router.post("/medications/compare", response_model=MedicationCompareResponse)
def compare_medications(
    payload: MedicationCompareRequest,
    db: Session = Depends(get_db),
) -> MedicationCompareResponse:
    unique_ids = list(dict.fromkeys(payload.medication_ids))
    if len(unique_ids) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Select at least two distinct medications to compare.",
        )

    fetched_meds = (
        db.query(Medication)
        .options(joinedload(Medication.documents))
        .filter(Medication.id.in_(unique_ids))
        .all()
    )
    if len(fetched_meds) < 2:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="One or more requested medications could not be found.",
        )

    med_by_id = {m.id: m for m in fetched_meds}
    meds = [med_by_id[mid] for mid in unique_ids if mid in med_by_id]

    not_doc_label = {
        "fr": "Non spécifié dans le label US FDA officiel",
        "ar": "غير محدد في نشرة FDA الرسمية",
        "en": "Not specified in official US FDA label",
    }.get(payload.language, "Not specified in official US FDA label")

    dim_specs = {
        "en": [
            ("Active Ingredients", lambda m: ", ".join(m.active_ingredients or []), False),
            ("Purpose", lambda m: getattr(m, "purpose", ""), False),
            ("Therapeutic Class", lambda m: m.therapeutic_class, False),
            ("Indications & Usage", lambda m: m.indications, True),
            ("Dosage & Administration", lambda m: m.posology, True),
            ("Contraindications", lambda m: m.contraindications, True),
            ("Warnings & Precautions", lambda m: m.warnings_precautions, True),
            ("Adverse Reactions", lambda m: m.side_effects, True),
            ("Drug Interactions", lambda m: m.interactions, True),
            ("Clinical Pharmacology", lambda m: getattr(m, "clinical_pharmacology", ""), True),
            ("Pregnancy", lambda m: getattr(m, "pregnancy", ""), True),
            ("Overdosage", lambda m: getattr(m, "overdosage", ""), True),
            ("OpenFDA Set ID / Authority", lambda m: f"{m.primary_source_authority} ({getattr(m, 'openfda_set_id', None) or 'N/A'})", False),
        ],
        "fr": [
            ("Substances Actives", lambda m: ", ".join(m.active_ingredients or []), False),
            ("Objet (Purpose)", lambda m: getattr(m, "purpose", ""), False),
            ("Classe Thérapeutique", lambda m: m.therapeutic_class, False),
            ("Indications & Usage", lambda m: m.indications, True),
            ("Posologie & Administration", lambda m: m.posology, True),
            ("Contre-indications", lambda m: m.contraindications, True),
            ("Mises en Garde & Précautions", lambda m: m.warnings_precautions, True),
            ("Effets Indésirables", lambda m: m.side_effects, True),
            ("Interactions Médicamenteuses", lambda m: m.interactions, True),
            ("Pharmacologie Clinique", lambda m: getattr(m, "clinical_pharmacology", ""), True),
            ("Grossesse & Allaitement (Pregnancy)", lambda m: getattr(m, "pregnancy", ""), True),
            ("Surdosage (Overdosage)", lambda m: getattr(m, "overdosage", ""), True),
            ("Source & OpenFDA Set ID", lambda m: f"{m.primary_source_authority} ({getattr(m, 'openfda_set_id', None) or 'N/A'})", False),
        ],
        "ar": [
            ("المواد الفعالة", lambda m: ", ".join(m.active_ingredients or []), False),
            ("هدف الاستعمال", lambda m: getattr(m, "purpose", ""), False),
            ("الفئة العلاجية", lambda m: m.therapeutic_class, False),
            ("دواعي الاستعمال", lambda m: m.indications, True),
            ("الجرعة وطريقة الاستعمال", lambda m: m.posology, True),
            ("موانع الاستعمال", lambda m: m.contraindications, True),
            ("التحذيرات والاحتياطات", lambda m: m.warnings_precautions, True),
            ("الأعراض الجانبية", lambda m: m.side_effects, True),
            ("التفاعلات الدوائية", lambda m: m.interactions, True),
            ("الخصائص الدوائية", lambda m: getattr(m, "clinical_pharmacology", ""), True),
            ("الحمل والرضاعة", lambda m: getattr(m, "pregnancy", ""), True),
            ("فرط الجرعة", lambda m: getattr(m, "overdosage", ""), True),
            ("المصدر ومعرف OpenFDA", lambda m: f"{m.primary_source_authority} ({getattr(m, 'openfda_set_id', None) or 'N/A'})", False),
        ],
    }

    selected_dims = dim_specs.get(payload.language, dim_specs["en"])
    matrix: List[ComparisonDimension] = []
    missing_fields: Dict[str, List[str]] = {
        f"{m.brand_name} ({m.generic_name})": [] for m in meds
    }

    for label, extractor_fn, check_missing in selected_dims:
        row_values: Dict[str, str] = {}
        for m in meds:
            col_key = f"{m.brand_name} ({m.generic_name})"
            raw_val = extractor_fn(m)
            if check_missing and _is_field_missing(raw_val):
                missing_fields[col_key].append(label)
                row_values[col_key] = not_doc_label
            else:
                row_values[col_key] = raw_val or not_doc_label
        matrix.append(ComparisonDimension(dimension=label, values=row_values))

    med_blobs = [
        f"{m.brand_name} {m.generic_name} {' '.join(m.active_ingredients or [])} {m.therapeutic_class or ''}"
        for m in meds
    ]
    interaction_alert = detect_comparison_interactions(med_blobs)
    duplication_alert = _detect_shared_active_ingredients(meds, payload.language)

    combined_alert = (
        f"{duplication_alert} | {interaction_alert}"
        if (duplication_alert and interaction_alert)
        else (duplication_alert or interaction_alert)
    )

    safety_flags: List[SafetyFlag] = []
    if duplication_alert:
        safety_flags.append(
            SafetyFlag(
                code="DRUG_INTERACTION_WARNING",
                severity="high",
                message=duplication_alert,
            )
        )
    if interaction_alert:
        safety_flags.append(
            SafetyFlag(
                code="DRUG_INTERACTION_WARNING",
                severity="high",
                message=interaction_alert,
            )
        )

    citations: List[SourceCitation] = []
    for med in meds:
        chunks = (
            db.query(DocumentChunk)
            .join(DocumentChunk.document)
            .filter(DocumentChunk.medication_id == med.id)
            .limit(2)
            .all()
        )
        for ch in chunks:
            doc = ch.document
            citations.append(
                SourceCitation(
                    chunk_id=ch.id,
                    document_id=doc.id,
                    document_title=doc.title,
                    source_authority=doc.source_authority,
                    source_url=doc.source_url,
                    original_language=str((doc.extracted_metadata or {}).get("original_language") or doc.language or "en"),
                    publication_date=doc.publication_date,
                    version=doc.version,
                    section_title=ch.section_title,
                    page_number=ch.page_number,
                    excerpt=ch.content[:480],
                    semantic_score=1.0,
                    bm25_score=1.0,
                    rerank_score=1.0,
                )
            )

    clinical_synthesis = _compose_comparative_synthesis(
        meds=meds,
        missing_fields=missing_fields,
        interaction_alert=interaction_alert,
        duplication_alert=duplication_alert,
        language=payload.language,
    )

    return MedicationCompareResponse(
        medications=[MedicationResponse.model_validate(m) for m in meds],
        matrix=matrix,
        missing_fields=missing_fields,
        ai_clinical_synthesis=clinical_synthesis,
        interaction_alert=combined_alert,
        safety_flags=safety_flags,
        citations=citations,
        disclaimer=get_disclaimer(payload.language),
    )
