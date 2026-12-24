"""BAAI/bge-reranker-v2-m3 Cross-Encoder & OpenFDA 12-Section Calibrated Clinical Reranker."""

import logging
import math
import os
import re
from typing import Dict, List, Literal, Set, Tuple
from app.core.config import get_settings
from app.retrieval.hybrid_retriever import RetrievedChunkCandidate
from app.retrieval.query_rewriter import (
    KNOWN_DRUG_ALIASES,
    alias_matches_text,
    extract_drug_mentions,
    normalize_for_match,
)

logger = logging.getLogger("medirag.reranker")

DEFAULT_BGE_RERANKER_MODEL = "BAAI/bge-reranker-v2-m3"
WORD_RE = re.compile(r"[\w\u0600-\u06FFÀ-ÿ]{3,}", flags=re.UNICODE)

STOPWORDS_RAW: Set[str] = {
    # English
    "what", "are", "the", "for", "this", "that", "with", "from", "and", "can", "how", "does",
    "medication", "medicine", "drug", "used", "about", "its", "when", "where", "which", "who",
    "whom", "whose", "should", "could", "would", "have", "has", "there", "any", "between", "two",
    "medications", "drugs", "official", "leaflet", "notice", "label", "fda", "openfda", "approved",
    "tell", "explain", "give", "details", "detail", "info", "infos", "information", "informations",
    "overview", "summary", "work", "works", "state", "states", "regarding", "according", "section",
    "during", "before", "after", "while", "under", "over", "into", "onto", "upon", "within", "without",
    "first", "second", "third", "fourth", "using", "uses", "such", "other", "than", "more", "main",
    "most", "less", "least", "also", "only", "must", "may", "might", "will", "shall", "being", "been",
    "pdf", "document", "documents", "file", "uploaded", "page", "pages", "medirag", "dailymed",
    # French
    "les", "des", "est", "que", "quoi", "quels", "quelles", "quel", "quelle", "sont", "dans",
    "pour", "avec", "sur", "une", "médicament", "medicament", "médicaments", "medicaments",
    "comment", "agit", "sert", "fonctionne", "marche", "c'est", "cest", "détails", "détail",
    "rôle", "role", "son", "ses", "leur", "leurs", "aux", "par", "plus", "tout", "tous",
    "toute", "toutes", "donne", "donner", "explique", "expliquer", "savoir", "connaitre",
    "connaître", "fiche", "monographie", "spécialité", "specialite", "produit", "utile",
    "utilisé", "utilise", "utilisée", "utilisee", "principaux", "principales", "importé", "importe",
    "fichier", "cette", "cet", "ces", "selon",
    # Moroccan Darija & Arabic
    "chno", "chnou", "ach", "achno", "kaydir", "tidir", "taydir", "chkaydir",
    "lach", "layach", "3lach", "kayssla7", "kaysla7", "dialach", "dyalach", "dialo", "dyalo",
    "kifach", "kaytkhad", "nakhdo", "ch7al", "chhal", "wach", "chkoun", "mayakhdoch",
    "had", "hada", "dwa", "ddwa", "howa", "hiya", "ma3loumat", "tafassil", "m3a",
    "ما", "هي", "ماهي", "ماهو", "هذا", "هذه", "الدواء", "دواء", "عن", "في", "من", "على", "هل",
    "كيف", "لماذا", "ماذا", "شنو", "اش", "كيدير", "لاش", "علاش", "كيصلح", "ديالاش",
    "ديالو", "كيفاش", "شحال", "معلومات", "تفاصيل", "يعمل", "يستخدم", "الملف", "الوثيقة",
}

GENERIC_CLINICAL_WORDS_RAW: Set[str] = {
    # English clinical nouns & verbs (12 OpenFDA sections)
    "dosage", "doses", "dose", "posology", "administration", "exact", "maximum", "daily", "adult",
    "adults", "pediatric", "children", "child", "tablet", "tablets", "capsule", "capsules", "oral",
    "take", "taking", "taken", "indication", "indications", "usage", "therapeutic", "purpose",
    "contraindication", "contraindications", "side", "effect", "effects", "adverse", "reactions",
    "reaction", "known", "common", "rare", "warning", "warnings", "boxed", "precaution", "precautions",
    "interaction", "interactions", "combine", "combining", "mix", "mixing", "together", "difference",
    "mentioned", "documented", "listed", "reported", "clinical", "pharmacology", "pharmacokinetics",
    "signs", "management", "pain", "fever", "headache", "infection", "treatment", "treat", "symptom",
    "symptoms", "mechanism", "action", "class", "active", "ingredient", "ingredients", "allergy",
    "hypersensitivity", "pregnancy", "pregnant", "lactation", "breastfeeding", "nursing", "trimester",
    "fetal", "overdosage", "overdose", "toxicity", "poisoning", "antidote", "bleeding", "cardiovascular",
    "gastrointestinal", "inhalation", "therapy", "prescribed", "prescribe", "administered", "administer",
    "recommended", "recommend", "schedule", "limit", "limits", "risks", "risk", "viral", "bacterial",
    "acute", "chronic", "severe", "mild", "moderate", "patient", "patients", "hepatic", "renal",
    "liver", "kidney", "hours", "days", "weeks", "months", "years", "substrates", "inhibition",
    "fetus", "toxic", "safe", "directions", "weekly", "monthly", "twice", "once", "hourly",
    "every", "minutes", "intravenous", "infusion", "injection", "subcutaneous", "intramuscular",
    "topical", "ophthalmic", "nasal", "protocol", "hospital", "settings", "syndrome", "refractory",
    # French clinical words
    "posologie", "contre", "contre-indication", "contre-indications", "effets", "effet",
    "indésirables", "indesirables", "indésirable", "indesirable", "secondaires", "secondaire",
    "précautions", "precautions", "précaution", "precaution", "mises", "mise", "garde",
    "prendre", "prise", "douleur", "douleurs", "fièvre", "fievre", "traitement", "traiter",
    "soigner", "soigne", "maladie", "maladies", "mécanisme", "mecanisme", "pharmacologie",
    "thérapeutique", "therapeutique", "usuelle", "adulte", "enfant", "enfants", "comprimé",
    "comprime", "comprimés", "gélule", "gelule", "sirop", "journalière", "maximale", "grossesse",
    "enceinte", "allaitement", "trimestre", "surdosage", "intoxication", "interdit",
    "déconseillé", "deconseille", "associer", "association", "mélanger", "melanger",
    "risque", "risques", "danger", "attention", "allergie", "bactériennes", "bacteriennes",
    "antibiotique", "antalgique", "estomac", "tension", "diabète", "diabete",
    # Arabic & Darija clinical words
    "a3rad", "la3rad", "janibiya", "adarar", "adrar", "khatar", "mamnou3", "memnou3", "i7tiyatat",
    "7tiyatat", "tahdirat", "tkhlit", "7aml", "7amla", "hamla",
    "الجرعة", "جرعة", "الأعراض", "اعراض", "أعراض", "الجانبية", "الآثار", "أضرار", "اضرار",
    "موانع", "ممنوع", "الاستعمال", "الاستخدام", "دواعي", "التفاعلات", "تفاعلات", "تفاعل",
    "الدوائية", "تحذيرات", "احتياطات", "مخاطر", "علاج", "لعلاج", "الحمل", "الرضاعة", "حامل",
    "زائدة", "فرط", "تسمم", "حساسية", "الخصائص",
}

STOPWORDS_NORM: Set[str] = {normalize_for_match(w) for w in STOPWORDS_RAW if normalize_for_match(w)}
GENERIC_CLINICAL_WORDS_NORM: Set[str] = {
    normalize_for_match(w) for w in GENERIC_CLINICAL_WORDS_RAW if normalize_for_match(w)
}

HEADER_ONLY_LINE_RE = re.compile(
    r"(?i)^(?:brand\s*name|nom\s*commercial|sp[ée]cialit[ée]|m[ée]dicament|medication|"
    r"generic\s*name|dci|inn|d[ée]nomination\s*commune|principe\s*actif|"
    r"active\s*ingredients?|active\s*substances?|substances?\s*actives?|"
    r"atc\s*code|code\s*atc|classe\s*atc|openfda\s*set\s*id|openfda\s*spl\s*set\s*id|set\s*id|"
    r"therapeutic\s*class|classe\s*th[ée]rapeutique|cat[ée]gorie|"
    r"dosage\s*forms?|forme[s]?(?:\s*pharmaceutique[s]?|\s*et\s*dosages?)?)\s*[:\-]"
)

MECHANISM_LINE_RE = re.compile(
    r"(?i)^(?:what\s*it\s*does(?:\s*/\s*mechanism)?|mechanism(?:\s*of\s*action|\s*summary)?|"
    r"m[ée]canisme(?:\s*d'action)?|r[ôo]le\s*th[ée]rapeutique|mode\s*d'action|purpose|en\s*bref|pr[ée]sentation|r[ée]sum[ée])\s*[:\-]"
)


def _analyze_chunk_substance(content: str) -> Tuple[Set[str], bool, bool]:
    kept_lines: List[str] = []
    has_body_beyond_mechanism = False
    for raw_line in (content or "").splitlines():
        line = raw_line.strip()
        if not line or HEADER_ONLY_LINE_RE.match(line):
            continue
        kept_lines.append(line)
        if not MECHANISM_LINE_RE.match(line):
            has_body_beyond_mechanism = True

    prose = " ".join(kept_lines).strip()
    tokens = {normalize_for_match(w) for w in WORD_RE.findall(prose) if len(w) >= 4}
    return tokens, bool(kept_lines), has_body_beyond_mechanism


def _section_diversity_bucket(section_title: str, has_body_beyond_mechanism: bool) -> str:
    lowered = (section_title or "").lower()
    if "pregnan" in lowered or "lactation" in lowered or "grossesse" in lowered:
        return "pregnancy"
    if "overdos" in lowered or "surdosage" in lowered:
        return "overdosage"
    if "pharmacolog" in lowered:
        return "clinical_pharmacology"
    if "posolog" in lowered or "dosage" in lowered:
        return "posology"
    if "contraindication" in lowered or "contre-indication" in lowered:
        return "contraindications"
    if "side effect" in lowered or "adverse" in lowered or "indésirable" in lowered or "indesirable" in lowered:
        return "side_effects"
    if "interaction" in lowered:
        return "interactions"
    if "warning" in lowered or "precaution" in lowered or "précaution" in lowered or "garde" in lowered:
        return "warnings"
    if "indication" in lowered and has_body_beyond_mechanism:
        return "indications"
    return "mechanism_overview"


SECTION_BOOST_MAP = [
    (
        [
            "pregnancy", "pregnant", "lactation", "breastfeeding", "breast-feeding", "nursing",
            "trimester", "fetal", "grossesse", "enceinte", "femme enceinte", "allaitement", "allaiter", "7amla", "hamla",
        ],
        ["Grossesse", "Pregnancy"],
    ),
    (
        [
            "overdosage", "overdose", "toxic dose", "poisoning", "antidote",
            "surdosage", "dose toxique", "intoxication", "trop pris",
        ],
        ["Surdosage", "Overdosage"],
    ),
    (
        [
            "clinical pharmacology", "pharmacology", "pharmacokinetics", "mechanism of action",
            "pharmacologie", "mécanisme d'action", "mecanisme d'action",
        ],
        ["Pharmacologie", "Clinical Pharmacology", "Présentation", "General Overview"],
    ),
    (
        [
            "contraindication", "contre-indication", "contre indication", "not take", "do not use",
            "ne jamais prendre", "ne pas prendre", "ne pas utiliser", "interdit", "mamnou3", "memnou3",
        ],
        ["Contre-indications", "Contraindications"],
    ),
    (
        [
            "side effect", "adverse", "indésirable", "indesirable", "secondaire",
            "a3rad", "adarar", "adrar",
        ],
        ["Effets indésirables", "Effets secondaires", "Side Effects", "Adverse Reactions"],
    ),
    (
        [
            "dosage", "dose", "dosing", "posolog", "administration", "maximum daily", "maximale",
            "how to take", "comment prendre", "comment le prendre", "combien", "kifach kaytkhad", "ch7al", "chhal",
        ],
        ["Posologie", "Posology & Dosage", "Dosage & Administration"],
    ),
    (
        [
            "precaution", "warning", "boxed", "précaution", "precautions", "garde", "attention", "i7tiyatat", "7tiyatat",
        ],
        ["Précautions", "Warnings & Precautions"],
    ),
    (
        [
            "interaction", "interact", "combine", "mix", "associer", "association", "mélanger", "melanger",
            "compatible avec", "prendre avec", "m3a dwa", "tkhlit",
        ],
        ["Interactions", "Drug Interactions"],
    ),
    (
        [
            "used for", "indication", "purpose", "treat", "sert", "à quoi sert", "a quoi sert", "utilisé", "utilise",
            "lach kayssla7", "lach kaysla7", "dialach", "dyalach", "chno tidir", "chno kaydir",
            "c'est quoi", "c est quoi", "comment agit", "détails", "details", "what does", "what is",
        ],
        ["Indications", "Présentation", "Purpose", "General Overview", "General Information"],
    ),
]


class RerankerService:
    """
    Cross-Encoder Reranker configured for BAAI/bge-reranker-v2-m3 with entity-strict
    calibrated clinical reranking fallback across all 12 OpenFDA & PDF sections.
    """

    def __init__(self) -> None:
        self._settings = get_settings()
        configured = os.environ.get("BGE_RERANKER_MODEL", "").strip()
        if not configured:
            raw_cfg = (self._settings.RERANKER_MODEL_NAME or "").strip()
            configured = (
                DEFAULT_BGE_RERANKER_MODEL
                if not raw_cfg or "ms-marco-MiniLM" in raw_cfg
                else raw_cfg
            )
        self.configured_model_name: str = configured
        self._cross_encoder = None
        self._load_attempted = False

    @property
    def model_label(self) -> str:
        if self._cross_encoder is not None:
            return self.configured_model_name
        return f"{self.configured_model_name} (calibrated-clinical)"

    def _ensure_model(self) -> None:
        if self._load_attempted:
            return
        self._load_attempted = True
        if self._settings.USE_LIGHTWEIGHT_EMBEDDINGS:
            return
        try:
            from sentence_transformers import CrossEncoder

            allow_remote = os.environ.get("ENABLE_HF_REMOTE_DOWNLOAD", "").strip().lower() in ("1", "true", "yes")
            self._cross_encoder = CrossEncoder(self.configured_model_name, local_files_only=not allow_remote)
            logger.info("Loaded CrossEncoder reranker: %s", self.configured_model_name)
        except Exception as exc:
            self._cross_encoder = None
            logger.info(
                "CrossEncoder '%s' not cached locally (%s); using calibrated clinical reranker.",
                self.configured_model_name,
                type(exc).__name__,
            )

    def rerank(
        self,
        original_query: str,
        rewritten_query: str,
        candidates: List[RetrievedChunkCandidate],
        top_k_override: int = 0,
        is_scoped: bool = False,
    ) -> Tuple[List[RetrievedChunkCandidate], float, Literal["high", "medium", "low", "insufficient"]]:
        if not candidates:
            return [], 0.0, "insufficient"

        self._ensure_model()
        top_n = top_k_override if top_k_override > 0 else self._settings.TOP_K_RERANK

        orig_lower = original_query.lower()
        orig_norm = normalize_for_match(original_query)
        q_drugs = extract_drug_mentions(rewritten_query)

        raw_q_terms: List[str] = []
        explicit_proper_identifiers: List[str] = []
        raw_words = WORD_RE.findall(original_query)
        for pos_idx, w in enumerate(raw_words):
            w_norm = normalize_for_match(w)
            if w_norm and w_norm not in STOPWORDS_NORM and w.lower() not in STOPWORDS_RAW:
                raw_q_terms.append(w.lower())
                # Detect mid-sentence capitalized drug names or alphanumeric drug codes (e.g. SpecialHospitalProtocol900)
                has_digit_and_alpha = any(c.isalpha() for c in w) and any(c.isdigit() for c in w)
                is_mid_cap = pos_idx > 0 and w[0].isupper() and w_norm not in GENERIC_CLINICAL_WORDS_NORM
                if (has_digit_and_alpha or is_mid_cap) and len(w_norm) >= 5:
                    explicit_proper_identifiers.append(w.lower())

        specific_subject_terms = [
            t
            for t in raw_q_terms
            if not t.isdigit()
            and normalize_for_match(t) not in GENERIC_CLINICAL_WORDS_NORM
            and t not in GENERIC_CLINICAL_WORDS_RAW
        ]

        is_overview_query = any(
            kw in orig_norm
            for kw in (
                "chno tidir", "chno kaydir", "ach kaydir", "lach kayssla7",
                "dialach", "details", "detail", "tafassil", "ma3loumat",
                "c'est quoi", "c est quoi", "qu'est-ce que", "what does",
                "what is", "overview", "monographie", "شنو كيدير", "لاش كيصلح", "ما هو", "تفاصيل",
            )
        )

        matched_section_groups: List[List[str]] = []
        for triggers, target_sections in SECTION_BOOST_MAP:
            if any(
                trig in orig_lower or (normalize_for_match(trig) and normalize_for_match(trig) in orig_norm)
                for trig in triggers
            ):
                matched_section_groups.append(target_sections)

        ce_probs: List[float] = []
        if self._cross_encoder is not None:
            try:
                pairs = [(rewritten_query, c.chunk.contextualized_content) for c in candidates]
                logits = self._cross_encoder.predict(pairs)
                ce_probs = [1.0 / (1.0 + math.exp(-float(val))) for val in logits]
            except Exception:
                ce_probs = []

        chunk_substances: Dict[str, Tuple[Set[str], bool, bool]] = {}

        for idx, cand in enumerate(candidates):
            chunk_lower = cand.chunk.contextualized_content.lower()
            chunk_norm = normalize_for_match(cand.chunk.contextualized_content)
            prose_tokens, has_prose, has_body_beyond_mech = _analyze_chunk_substance(cand.chunk.content)
            chunk_substances[cand.chunk.id] = (prose_tokens, has_prose, has_body_beyond_mech)

            subject_missing = False
            entity_score = 0.75 if is_scoped else 0.5
            if q_drugs:
                matched_drugs = sum(
                    1
                    for drug in q_drugs
                    if any(
                        alias_matches_text(alias, chunk_lower, chunk_norm)
                        for alias in KNOWN_DRUG_ALIASES.get(drug, [drug])
                    )
                )
                if matched_drugs > 0:
                    entity_score = 1.0
                elif is_scoped:
                    entity_score = 0.65
                else:
                    entity_score = 0.02
                    subject_missing = True
            elif is_scoped:
                # Document or medication was explicitly scoped by the caller (e.g. POST /api/documents/{id}/query)
                if specific_subject_terms:
                    subject_hits = sum(
                        1
                        for t in specific_subject_terms
                        if t in chunk_lower or normalize_for_match(t) in chunk_norm
                    )
                    entity_score = 0.70 + 0.30 * (subject_hits / len(specific_subject_terms))
                else:
                    entity_score = 0.90
            elif specific_subject_terms:
                if explicit_proper_identifiers and not any(
                    pid in chunk_lower or normalize_for_match(pid) in chunk_norm
                    for pid in explicit_proper_identifiers
                ):
                    entity_score = 0.02
                    subject_missing = True
                else:
                    subject_hits = sum(
                        1
                        for t in specific_subject_terms
                        if t in chunk_lower or normalize_for_match(t) in chunk_norm
                    )
                    entity_score = subject_hits / len(specific_subject_terms)
                    if subject_hits == 0:
                        entity_score = 0.02
                        subject_missing = True
            elif raw_q_terms:
                term_hits = sum(
                    1
                    for t in raw_q_terms
                    if t in chunk_lower or normalize_for_match(t) in chunk_norm
                )
                entity_score = term_hits / len(raw_q_terms)
                if term_hits == 0 and cand.bm25_score < 0.05:
                    entity_score = 0.04
                    subject_missing = True

            section_boost = 0.0
            if not subject_missing:
                sec_lower = cand.chunk.section_title.lower()
                for target_sections in matched_section_groups:
                    if any(ts.lower() in sec_lower for ts in target_sections):
                        section_boost = max(section_boost, 0.22)

                if is_overview_query:
                    if "indication" in sec_lower and has_body_beyond_mech:
                        section_boost = max(section_boost, 0.19)
                    elif any(
                        core_s in sec_lower
                        for core_s in ("posolog", "dosage", "contraindication", "side effect", "adverse", "indésirable", "purpose")
                    ):
                        section_boost = max(section_boost, 0.15)
                    elif any(core_s in sec_lower for core_s in ("warning", "precaution", "interaction", "pregnan", "overdos", "pharmacolog")):
                        section_boost = max(section_boost, 0.11)

                if not has_prose:
                    section_boost -= 0.14

            lexical_overlap = 0.0
            if raw_q_terms:
                lexical_overlap = sum(
                    1
                    for t in raw_q_terms
                    if t in chunk_lower or normalize_for_match(t) in chunk_norm
                ) / len(raw_q_terms)
            elif (q_drugs or is_scoped) and not subject_missing:
                lexical_overlap = 1.0

            clinical_score = (
                0.45 * cand.hybrid_score
                + 0.35 * entity_score
                + 0.20 * lexical_overlap
                + section_boost
            )

            if subject_missing:
                clinical_score = min(clinical_score * 0.15, 0.08)

            if ce_probs:
                final_score = 0.55 * ce_probs[idx] + 0.45 * clinical_score
                if subject_missing:
                    final_score = min(final_score * 0.2, 0.09)
            else:
                final_score = clinical_score

            cand.rerank_score = round(max(0.0, min(1.0, final_score)), 4)

        candidates.sort(key=lambda c: c.rerank_score, reverse=True)
        eligible = [c for c in candidates if c.rerank_score >= self._settings.MIN_CONFIDENCE_THRESHOLD]

        if not eligible:
            top_raw = candidates[0].rerank_score if candidates else 0.0
            return [], round(top_raw, 4), "insufficient"

        deduped: List[RetrievedChunkCandidate] = []
        kept_token_sets_by_doc: Dict[str, List[Set[str]]] = {}
        for cand in eligible:
            prose_tokens, has_prose, _ = chunk_substances.get(cand.chunk.id, (set(), True, True))
            if not has_prose and len(eligible) > 1:
                continue
            doc_sets = kept_token_sets_by_doc.setdefault(cand.document.id, [])
            is_redundant = False
            if prose_tokens:
                for prev_tokens in doc_sets:
                    if not prev_tokens:
                        continue
                    smaller = min(len(prose_tokens), len(prev_tokens))
                    overlap_ratio = len(prose_tokens & prev_tokens) / max(1, smaller)
                    if overlap_ratio >= 0.75:
                        is_redundant = True
                        break
            if not is_redundant:
                deduped.append(cand)
                if prose_tokens:
                    doc_sets.append(prose_tokens)

        if not deduped:
            deduped = eligible

        if is_overview_query or len(matched_section_groups) >= 2:
            selected: List[RetrievedChunkCandidate] = []
            seen_buckets: Set[str] = set()
            for cand in deduped:
                _, _, has_body_beyond_mech = chunk_substances.get(cand.chunk.id, (set(), True, True))
                bucket = _section_diversity_bucket(cand.chunk.section_title, has_body_beyond_mech)
                if bucket not in seen_buckets:
                    selected.append(cand)
                    seen_buckets.add(bucket)
                    if len(selected) >= top_n:
                        break
            if len(selected) < top_n:
                selected_ids = {c.chunk.id for c in selected}
                for cand in deduped:
                    if cand.chunk.id not in selected_ids:
                        selected.append(cand)
                        if len(selected) >= top_n:
                            break
        else:
            selected = deduped[:top_n]

        top_score = selected[0].rerank_score
        mean_top = sum(c.rerank_score for c in selected[: min(3, len(selected))]) / min(3, len(selected))
        confidence = round(min(0.99, 0.65 * top_score + 0.35 * mean_top), 4)

        if confidence >= 0.68:
            quality: Literal["high", "medium", "low", "insufficient"] = "high"
        elif confidence >= 0.42:
            quality = "medium"
        elif confidence >= self._settings.MIN_CONFIDENCE_THRESHOLD:
            quality = "low"
        else:
            quality = "insufficient"

        return selected, confidence, quality


reranker_service = RerankerService()
