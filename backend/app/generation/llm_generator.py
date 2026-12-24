"""MediRAG Ollama + Llama 3 Clinical LLM & Grounded OpenFDA / PDF Synthesis Engine (12 OpenFDA Sections)."""

from dataclasses import dataclass
import json
import logging
import os
from pathlib import Path
import re
import time
from typing import Any, Dict, List, Optional, Set, Tuple
import urllib.error
import urllib.request

from langchain_core.messages import HumanMessage, SystemMessage
from app.core.config import get_settings
from app.retrieval.hybrid_retriever import RetrievedChunkCandidate
from app.retrieval.query_rewriter import detect_query_intents, extract_drug_mentions, normalize_for_match
from app.safety.guardrails import DOSAGE_TOKEN_REGEX, INSUFFICIENT_INFO_CANONICAL
from app.utils.lang_detect import get_translation_provenance_notice

logger = logging.getLogger("medirag.generator")

LANGUAGE_NAMES = {
    "en": "English",
    "fr": "French",
    "ar": "Modern Standard Arabic",
}

FOLLOW_UP_TEMPLATES: Dict[str, List[str]] = {
    "en": [
        "What are the contraindications and boxed warnings in the FDA label?",
        "What does the FDA label state regarding pregnancy and clinical pharmacology?",
        "Are there documented drug interactions or overdosage instructions?",
    ],
    "fr": [
        "Quelles sont les contre-indications et mises en garde du label FDA ?",
        "Que précise la notice officielle concernant la grossesse et la pharmacologie clinique ?",
        "Quelles sont les interactions médicamenteuses et la conduite en cas de surdosage ?",
    ],
    "ar": [
        "ما هي موانع الاستعمال والتحذيرات الموثقة في نشرة FDA؟",
        "ماذا تذكر النشرة الرسمية بخصوص الحمل والخصائص الدوائية؟",
        "ما هي التفاعلات الدوائية وإجراءات التعامل مع الجرعة الزائدة؟",
    ],
}

SECTION_LABELS: Dict[str, Dict[str, str]] = {
    "fr": {
        "overview": "Aperçu & Objet Thérapeutique (Purpose)",
        "indications": "Indications & Usage (À quoi ça sert ?)",
        "posology": "Posologie & Mode d'administration",
        "contraindications": "Contre-indications",
        "warnings": "Mises en garde & Précautions",
        "interactions": "Interactions médicamenteuses",
        "side_effects": "Effets indésirables (Adverse Reactions)",
        "clinical_pharmacology": "Pharmacologie clinique & Mécanisme d'action",
        "pregnancy": "Grossesse & Allaitement (Pregnancy)",
        "overdosage": "Surdosage (Overdosage)",
        "composition": "Substances actives & Composition",
        "storage": "Conservation & Informations réglementaires",
    },
    "en": {
        "overview": "Overview & Purpose",
        "indications": "Indications & Usage",
        "posology": "Dosage & Administration",
        "contraindications": "Contraindications",
        "warnings": "Warnings & Precautions",
        "interactions": "Drug Interactions",
        "side_effects": "Adverse Reactions (Side Effects)",
        "clinical_pharmacology": "Clinical Pharmacology & Mechanism",
        "pregnancy": "Pregnancy & Lactation",
        "overdosage": "Overdosage Management",
        "composition": "Active Ingredients & Composition",
        "storage": "Storage & Regulatory Particulars",
    },
    "ar": {
        "overview": "نظرة عامة وهدف الاستعمال",
        "indications": "دواعي الاستعمال المعتمدة",
        "posology": "الجرعة وطريقة الاستعمال",
        "contraindications": "موانع الاستعمال",
        "warnings": "التحذيرات والاحتياطات",
        "interactions": "التفاعلات الدوائية",
        "side_effects": "الأعراض والآثار الجانبية",
        "clinical_pharmacology": "الخصائص الدوائية وآلية العمل",
        "pregnancy": "الحمل والرضاعة",
        "overdosage": "فرط الجرعة والتسمم",
        "composition": "المواد الفعالة والتركيب",
        "storage": "الحفظ والمعلومات التنظيمية",
    },
}


@dataclass
class DiscoveredLLMProvider:
    provider_name: str
    api_key: str
    base_url: str
    model_name: str


_DOTENV_CACHE: Optional[Dict[str, str]] = None
_OLLAMA_LAST_PROBE_TS: float = 0.0
_OLLAMA_MODEL_CACHE: Optional[str] = None
_OLLAMA_REACHABLE: bool = False
_DISABLED_PROVIDER_KEYS: Set[str] = set()

METADATA_LINE_PATTERNS: List[Tuple[str, re.Pattern]] = [
    ("brand_name", re.compile(r"(?i)^(?:brand\s*name|nom\s*commercial|sp[ée]cialit[ée]|medication|اسم\s*الدواء)\s*[:\-]\s*(.+)$")),
    ("generic_name", re.compile(r"(?i)^(?:generic\s*name|dci|inn|d[ée]nomination\s*commune|الاسم\s*العلمي)\s*[:\-]\s*(.+)$")),
    ("active_ingredients", re.compile(r"(?i)^(?:active\s*ingredients?|active\s*substances?|substances?\s*actives?|المادة\s*الفعالة)\s*[:\-]\s*(.+)$")),
    ("openfda_set_id", re.compile(r"(?i)^(?:openfda\s*(?:spl\s*)?set\s*id|fda\s*set\s*id|set\s*id)\s*[:\-]\s*(.+)$")),
    ("therapeutic_class", re.compile(r"(?i)^(?:therapeutic\s*class|classe\s*th[ée]rapeutique|pharmacotherapeutic\s*group|الفئة\s*العلاجية)\s*[:\-]\s*(.+)$")),
    ("dosage_forms", re.compile(r"(?i)^(?:dosage\s*forms?|forme[s]?\s*pharmaceutique[s]?|galenic\s*form|الشكل\s*الصيدلاني)\s*[:\-]\s*(.+)$")),
    ("purpose", re.compile(r"(?i)^(?:purpose|objet)\s*[:\-]\s*(.+)$")),
    ("mechanism", re.compile(r"(?i)^(?:what\s*it\s*does(?:\s*/\s*mechanism)?|mechanism(?:\s*of\s*action|\s*summary)?|m[ée]canisme(?:\s*d'action)?|mode\s*d'action)\s*[:\-]\s*(.+)$")),
]

INLINE_SECTION_HEADING_PATTERNS: List[Tuple[str, re.Pattern]] = [
    ("pregnancy", re.compile(r"(?i)^(?:8\.?\s*)?(?:pregnancy(?:\s*(?:&|and|or)\s*(?:lactation|breast[- ]?feeding))?|grossesse(?:\s+et\s+allaitement)?|الحمل(?:\s*والرضاعة)?)\s*:?$")),
    ("overdosage", re.compile(r"(?i)^(?:10\.?\s*)?(?:overdosage|overdose|surdosage|فرط\s+الجرعة)\s*:?$")),
    ("clinical_pharmacology", re.compile(r"(?i)^(?:12\.?\s*)?(?:clinical\s+pharmacology|pharmacologie\s+clinique|mechanism\s+of\s+action|آلية\s+العمل)\s*:?$")),
    ("contraindications", re.compile(r"(?i)^(?:4\.?\s*|3\.?\s*)?(?:contre[- ]?indications?|contra[- ]?indications?|ne\s+jamais\s+prendre|do\s+not\s+take|موانع\s+الاستعمال)\s*:?$")),
    ("posology", re.compile(r"(?i)^(?:2\.?\s*)?(?:posologie(?:\s+et\s+mode\s+d'administration)?|posology(?:\s*&\s*dosage)?|dosage(?:\s+and\s+administration)?|mode\s+d'administration|الجرعة(?:\s*وطريقة\s*الاستعمال)?)\s*:?$")),
    ("warnings", re.compile(r"(?i)^(?:5\.?\s*|4\.?\s*)?(?:mises?\s+en\s+garde(?:\s+et\s+pr[ée]cautions(?:\s+d'emploi)?)?|pr[ée]cautions?\s+d'emploi|warnings?(?:\s*(?:&|and)\s*precautions?)?|boxed\s+warning|special\s+warnings|التحذيرات(?:\s*والاحتياطات)?)\s*:?$")),
    ("interactions", re.compile(r"(?i)^(?:7\.?\s*|5\.?\s*)?(?:interactions?(?:\s+m[ée]dicamenteuses)?|drug\s+interactions?|التفاعلات\s+الدوائية)\s*:?$")),
    ("side_effects", re.compile(r"(?i)^(?:6\.?\s*)?(?:effets?\s+ind[ée]sirables?|effets?\s+secondaires?|side\s+effects?|adverse\s+reactions?|الأعراض\s+الجانبية|الآثار\s+الجانبية)\s*:?$")),
    ("indications", re.compile(r"(?i)^(?:1\.?\s*)?(?:indications?(?:\s+th[ée]rapeutiques|\s+and\s+usage)?|therapeutic\s+indications?|purpose|دواعي\s+الاستعمال)\s*:?$")),
]


def _load_dotenv_fallbacks() -> Dict[str, str]:
    global _DOTENV_CACHE
    if _DOTENV_CACHE is not None:
        return _DOTENV_CACHE

    values: Dict[str, str] = {}
    backend_dir = Path(__file__).resolve().parents[2]
    for path in (Path(".env"), Path("../.env"), backend_dir / ".env", backend_dir.parent / ".env"):
        try:
            if path.is_file():
                for raw_line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
                    line = raw_line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    k, v = line.split("=", 1)
                    k = k.strip()
                    v = v.strip().strip('"').strip("'")
                    if k and v and k not in values:
                        values[k] = v
        except OSError:
            continue

    _DOTENV_CACHE = values
    return values


def _get_env_key(name: str) -> str:
    val = os.environ.get(name, "").strip()
    if val:
        return val
    return _load_dotenv_fallbacks().get(name, "").strip()


def _resolve_ollama_base_url() -> str:
    settings = get_settings()
    raw = (
        _get_env_key("OLLAMA_BASE_URL")
        or _get_env_key("OLLAMA_HOST")
        or settings.OLLAMA_BASE_URL
        or "http://localhost:11434"
    )
    return raw.rstrip("/")


def _resolve_configured_ollama_model() -> str:
    settings = get_settings()
    return _get_env_key("OLLAMA_MODEL") or settings.OLLAMA_MODEL or "llama3"


def _probe_local_ollama(force: bool = False) -> Optional[str]:
    """
    Probe local Ollama daemon (`/api/tags`) with short timeout and 8s cache TTL.
    Prefers configured `OLLAMA_MODEL` (default `llama3`) when installed locally.
    """
    global _OLLAMA_LAST_PROBE_TS, _OLLAMA_MODEL_CACHE, _OLLAMA_REACHABLE

    if _get_env_key("DISABLE_OLLAMA_PROBE").lower() in ("1", "true", "yes"):
        _OLLAMA_REACHABLE = False
        _OLLAMA_MODEL_CACHE = None
        return None

    now = time.monotonic()
    if not force and _OLLAMA_LAST_PROBE_TS > 0 and (now - _OLLAMA_LAST_PROBE_TS) < 8.0:
        return _OLLAMA_MODEL_CACHE if _OLLAMA_REACHABLE else None

    _OLLAMA_LAST_PROBE_TS = now
    ollama_host = _resolve_ollama_base_url()
    preferred_model = _resolve_configured_ollama_model()
    req = urllib.request.Request(f"{ollama_host}/api/tags", method="GET")
    try:
        with urllib.request.urlopen(req, timeout=0.35) as resp:
            if resp.status != 200:
                _OLLAMA_REACHABLE = False
                _OLLAMA_MODEL_CACHE = None
                return None
            payload = json.loads(resp.read().decode("utf-8", errors="ignore"))
            models = payload.get("models") or []
            skip_markers = ("embed", "bge", "minilm", "rerank", "e5-", "paraphrase")
            chat_models = [
                str(item.get("name") or item.get("model") or "").strip()
                for item in models
                if str(item.get("name") or item.get("model") or "").strip()
                and not any(m in str(item.get("name") or item.get("model") or "").lower() for m in skip_markers)
            ]
            if not chat_models:
                _OLLAMA_REACHABLE = False
                _OLLAMA_MODEL_CACHE = None
                return None

            _OLLAMA_REACHABLE = True
            pref_lower = preferred_model.lower()
            for cm in chat_models:
                if cm.lower() == pref_lower or cm.lower().startswith(f"{pref_lower}:") or cm.lower().startswith(pref_lower):
                    _OLLAMA_MODEL_CACHE = "llama3" if cm.lower().startswith("llama3:latest") else cm
                    return cm

            for fallback_pref in ("llama3", "qwen2.5", "mistral", "gemma2", "gemma"):
                for cm in chat_models:
                    if cm.lower().startswith(fallback_pref):
                        _OLLAMA_MODEL_CACHE = cm
                        return cm

            _OLLAMA_MODEL_CACHE = chat_models[0]
            return _OLLAMA_MODEL_CACHE
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        _OLLAMA_REACHABLE = False
        _OLLAMA_MODEL_CACHE = None
        return None


def get_ollama_runtime_status() -> Dict[str, Any]:
    """Return non-failing Ollama Llama 3 runtime health status for /api/ingestion/status and /health."""
    configured_model = _resolve_configured_ollama_model()
    base_url = _resolve_ollama_base_url()
    detected = _probe_local_ollama()
    if detected:
        return {
            "ollama_status": "online",
            "ollama_reachable": True,
            "ollama_model": detected,
            "ollama_base_url": base_url,
            "generation_mode": f"ollama:{'llama3' if detected.startswith('llama3') else detected}",
        }
    return {
        "ollama_status": "offline (grounded_extractive_fallback)",
        "ollama_reachable": False,
        "ollama_model": configured_model,
        "ollama_base_url": base_url,
        "generation_mode": "grounded_extractive_fallback (ollama offline)",
    }


def discover_active_llm_provider() -> Optional[DiscoveredLLMProvider]:
    settings = get_settings()
    preferred_provider = (os.environ.get("LLM_PROVIDER") or settings.LLM_PROVIDER or "ollama").strip().lower()

    # 1. Default MediRAG priority: Local Ollama + Llama 3
    if preferred_provider == "ollama":
        ollama_model = _probe_local_ollama()
        if ollama_model and f"ollama:{ollama_model}" not in _DISABLED_PROVIDER_KEYS:
            ollama_host = _resolve_ollama_base_url()
            return DiscoveredLLMProvider(
                provider_name="ollama",
                api_key="ollama",
                base_url=f"{ollama_host}/v1",
                model_name=ollama_model,
            )
        return None

    # 2. Optional cloud LLM fallback if explicitly configured with valid credits
    primary_key = os.environ.get("LLM_API_KEY", "").strip()
    if primary_key is None or "LLM_API_KEY" not in os.environ:
        primary_key = settings.LLM_API_KEY.strip() or _get_env_key("LLM_API_KEY") or _get_env_key("OPENAI_API_KEY")

    if primary_key and primary_key not in _DISABLED_PROVIDER_KEYS:
        base_url = settings.LLM_BASE_URL.strip()
        model_name = settings.LLM_MODEL_NAME.strip()
        if model_name == "llama3" and "openai.com" in base_url:
            model_name = "gpt-4o-mini"
        if primary_key.startswith("gsk_") and "openai.com" in base_url:
            return DiscoveredLLMProvider(
                provider_name="groq",
                api_key=primary_key,
                base_url="https://api.groq.com/openai/v1",
                model_name=_get_env_key("GROQ_MODEL") or "llama-3.3-70b-versatile",
            )
        if primary_key.startswith("AIza") and "openai.com" in base_url:
            return DiscoveredLLMProvider(
                provider_name="gemini",
                api_key=primary_key,
                base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
                model_name=_get_env_key("GEMINI_MODEL") or "gemini-2.5-flash",
            )
        return DiscoveredLLMProvider(
            provider_name="openai_compatible",
            api_key=primary_key,
            base_url=_get_env_key("OPENAI_BASE_URL") or base_url,
            model_name=_get_env_key("OPENAI_MODEL") or model_name,
        )

    groq_key = _get_env_key("GROQ_API_KEY")
    if groq_key and groq_key not in _DISABLED_PROVIDER_KEYS:
        return DiscoveredLLMProvider(
            provider_name="groq",
            api_key=groq_key,
            base_url="https://api.groq.com/openai/v1",
            model_name=_get_env_key("GROQ_MODEL") or "llama-3.3-70b-versatile",
        )

    gemini_key = _get_env_key("GEMINI_API_KEY") or _get_env_key("GOOGLE_API_KEY")
    if gemini_key and gemini_key not in _DISABLED_PROVIDER_KEYS:
        return DiscoveredLLMProvider(
            provider_name="gemini",
            api_key=gemini_key,
            base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
            model_name=_get_env_key("GEMINI_MODEL") or "gemini-2.5-flash",
        )

    # 3. Secondary Ollama check if LLM_PROVIDER was set to something else without a key
    if preferred_provider != "ollama":
        ollama_model = _probe_local_ollama()
        if ollama_model and f"ollama:{ollama_model}" not in _DISABLED_PROVIDER_KEYS:
            ollama_host = _resolve_ollama_base_url()
            return DiscoveredLLMProvider(
                provider_name="ollama",
                api_key="ollama",
                base_url=f"{ollama_host}/v1",
                model_name=ollama_model,
            )

    return None


def _canonical_section_key(section_title: str) -> str:
    lowered = (section_title or "").lower()
    if "pregnancy" in lowered or "lactation" in lowered or "grossesse" in lowered:
        return "pregnancy"
    if "overdos" in lowered or "surdosage" in lowered:
        return "overdosage"
    if "pharmacolog" in lowered:
        return "clinical_pharmacology"
    if "contraindication" in lowered or "contre-indication" in lowered:
        return "contraindications"
    if "posolog" in lowered or "dosage" in lowered:
        return "posology"
    if "interaction" in lowered:
        return "interactions"
    if "warning" in lowered or "precaution" in lowered or "garde" in lowered:
        return "warnings"
    if "side effect" in lowered or "adverse" in lowered or "indésirable" in lowered or "indesirable" in lowered:
        return "side_effects"
    if "indication" in lowered:
        return "indications"
    if "purpose" in lowered:
        return "overview"
    if "composition" in lowered or "ingredient" in lowered:
        return "composition"
    if "storage" in lowered or "regulatory" in lowered or "conservation" in lowered:
        return "storage"
    return "overview"


def _strip_dosage_tokens(label: str) -> str:
    cleaned = DOSAGE_TOKEN_REGEX.sub("", label or "")
    cleaned = re.sub(r"\(\s*[/,\-–—]*\s*\)", "", cleaned)
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip(" -–—/,")
    return cleaned


def _clean_short_label(raw_label: str) -> str:
    no_parens = re.sub(r"\s*\([^)]*\)", "", (raw_label or "")).strip() or (raw_label or "").strip()
    return _strip_dosage_tokens(no_parens).strip()


def _parse_chunk_segments_and_meta(content: str, default_sec_key: str) -> Tuple[List[Tuple[str, str]], Dict[str, str]]:
    meta: Dict[str, str] = {}
    segments: List[Tuple[str, List[str]]] = []
    current_sec = default_sec_key
    current_lines: List[str] = []

    for raw_line in (content or "").splitlines():
        line = raw_line.strip()
        if not line:
            continue

        clean_hdr = line.lstrip("#*- ").strip().rstrip(":")
        switched_sec: Optional[str] = None
        if 3 <= len(clean_hdr) <= 80:
            for target_sec, hdr_pat in INLINE_SECTION_HEADING_PATTERNS:
                if hdr_pat.match(clean_hdr):
                    switched_sec = target_sec
                    break
        if switched_sec is not None:
            if current_lines:
                segments.append((current_sec, current_lines))
                current_lines = []
            current_sec = switched_sec
            continue

        matched_meta = False
        for key, pattern in METADATA_LINE_PATTERNS:
            m = pattern.match(line)
            if m:
                val = m.group(1).strip().rstrip(".")
                if val:
                    meta[key] = val
                    if key in ("mechanism", "purpose"):
                        prose_sentence = val if val.endswith((".", "!", "?", "؟")) else f"{val}."
                        segments.append(("overview", [prose_sentence]))
                matched_meta = True
                break
        if not matched_meta:
            cleaned_line = re.sub(r"(?i)^(?:indications?\s+th[ée]rapeutiques?|indications?\s+summary)\s*:\s*", "", line)
            current_lines.append(cleaned_line)

    if current_lines:
        segments.append((current_sec, current_lines))

    cleaned_segments: List[Tuple[str, str]] = []
    for sec_k, seg_lines in segments:
        joined = re.sub(r"\s{2,}", " ", " ".join(seg_lines).strip())
        if joined:
            cleaned_segments.append((sec_k, joined))

    return cleaned_segments, meta


def _format_prose_with_citation(prose: str, source_tags: List[str]) -> str:
    text = (prose or "").strip()
    if not text:
        return ""
    trailing_punct = "."
    if text[-1] in (".", "!", "?", "؟"):
        trailing_punct = text[-1]
        text = text[:-1].rstrip()

    cite_str = " ".join(dict.fromkeys(source_tags))
    return f"{text} {cite_str}{trailing_punct}"


def _build_contextual_follow_ups(
    brand_label: str,
    primary_intent: str,
    language: str,
) -> List[str]:
    med = brand_label or ("ce médicament" if language == "fr" else ("هذا الدواء" if language == "ar" else "this medication"))

    if language == "fr":
        pool = [
            ("indications", f"Quelles sont les indications et l'usage approuvé de {med} ?"),
            ("contraindications", f"Quelles sont les contre-indications de {med} ?"),
            ("side_effects", f"Quels sont les effets secondaires documentés de {med} ?"),
            ("interactions", f"Quelles sont les interactions médicamenteuses de {med} ?"),
            ("clinical_pharmacology", f"Quelle est la pharmacologie clinique de {med} ?"),
        ]
    elif language == "ar":
        pool = [
            ("indications", f"ما هي دواعي استعمال {med}؟"),
            ("contraindications", f"ما هي موانع استعمال {med}؟"),
            ("side_effects", f"ما هي الأعراض الجانبية الموثقة لدواء {med}؟"),
            ("interactions", f"ما هي التفاعلات الدوائية لدواء {med}؟"),
            ("pregnancy", f"ماذا تذكر النشرة حول الحمل والرضاعة لدواء {med}؟"),
        ]
    else:
        pool = [
            ("indications", f"What are the FDA-approved indications and purpose for {med}?"),
            ("contraindications", f"What are the contraindications listed for {med}?"),
            ("side_effects", f"What adverse reactions and side effects are reported for {med}?"),
            ("interactions", f"What drug interactions are documented for {med}?"),
            ("clinical_pharmacology", f"What is the clinical pharmacology of {med}?"),
        ]

    filtered = [q for key, q in pool if key != primary_intent]
    return filtered[:3]


def _extract_candidate_brand(cand: RetrievedChunkCandidate) -> Tuple[str, str, str]:
    doc_meta = cand.document.extracted_metadata or {}
    chunk_meta = cand.chunk.metadata_json or {}
    brand = str(chunk_meta.get("brand_name") or chunk_meta.get("medication_name") or doc_meta.get("brand_name") or "").strip()
    generic = str(chunk_meta.get("generic_name") or doc_meta.get("generic_name") or "").strip()
    set_id = str(chunk_meta.get("openfda_set_id") or doc_meta.get("openfda_set_id") or doc_meta.get("set_id") or "").strip()
    if not brand and cand.document.title:
        brand = cand.document.title.split("—")[0].split("(")[0].strip()
    brand_clean = _clean_short_label(brand) or "Medication"
    generic_clean = _clean_short_label(generic)
    if generic_clean.lower() == brand_clean.lower():
        generic_clean = ""
    return brand_clean, generic_clean, _strip_dosage_tokens(set_id)


def _source_tag_for_candidate(idx: int, cand: RetrievedChunkCandidate) -> str:
    kb = getattr(cand.document, "kb_type", "openfda")
    if kb == "uploaded_pdf" and cand.chunk.page_number >= 1:
        return f"[Source {idx}, p. {cand.chunk.page_number}]"
    return f"[Source {idx}]"


def _build_multi_drug_comparison_answer(
    candidates: List[RetrievedChunkCandidate],
    language: str,
) -> Tuple[str, Optional[str], str, str]:
    lang = language if language in ("fr", "en", "ar") else "en"
    grouped: Dict[str, Dict[str, object]] = {}

    for idx, cand in enumerate(candidates, start=1):
        brand_clean, generic_clean, _ = _extract_candidate_brand(cand)
        key = normalize_for_match(brand_clean)
        entry = grouped.setdefault(
            key,
            {"brand": brand_clean, "generic": generic_clean, "bullets": [], "seen": set()},
        )
        default_sec = _canonical_section_key(cand.chunk.section_title)
        segments, _ = _parse_chunk_segments_and_meta(cand.chunk.content, default_sec)
        sec_labels = SECTION_LABELS[lang]
        src_tag = _source_tag_for_candidate(idx, cand)
        for sec_key, prose in segments:
            fp = re.sub(r"\W+", "", prose.lower())[:180]
            seen_set: Set[str] = entry["seen"]  # type: ignore[assignment]
            if fp in seen_set:
                continue
            seen_set.add(fp)
            bullets_list: List[str] = entry["bullets"]  # type: ignore[assignment]
            if len(bullets_list) < 3:
                label = sec_labels.get(sec_key, sec_labels["indications"])
                bullets_list.append(f"- **{label}** : {_format_prose_with_citation(prose, [src_tag])}")

    med_entries = list(grouped.values())
    names_title = " vs ".join(str(e["brand"]) for e in med_entries[:3])
    lines: List[str] = [f"### {names_title}", ""]

    if lang == "fr":
        lines.append(
            f"**En résumé :** Voici les données comparatives entre **{names_title}** extraites des notices indexées :"
        )
    elif lang == "ar":
        lines.append(f"**باختصار:** فيما يلي أهم المعطيات المقارنة بين **{names_title}** حسب الوثائق المفهرسة:")
    else:
        lines.append(f"**Summary:** Key documented statements comparing **{names_title}** from the indexed labeling:")

    for entry in med_entries[:3]:
        b_name = str(entry["brand"])
        g_name = str(entry["generic"])
        header = f"{b_name} ({g_name})" if g_name else b_name
        lines.extend(["", f"#### {header}"])
        bullets: List[str] = entry["bullets"]  # type: ignore[assignment]
        lines.extend(bullets)

    first_doc = candidates[0].document
    orig_lang = str((first_doc.extracted_metadata or {}).get("original_language") or first_doc.language or "en")
    trans_note = get_translation_provenance_notice(lang, orig_lang, is_openfda=(getattr(first_doc, "kb_type", "openfda") == "openfda"))
    lines.append("")
    if trans_note:
        lines.append(f"*{trans_note}*")

    first_brand = str(med_entries[0]["brand"]) if med_entries else ""
    return "\n".join(lines), None, first_brand, "overview"


def _build_extractive_grounded_answer(
    question: str,
    candidates: List[RetrievedChunkCandidate],
    language: str,
) -> Tuple[str, Optional[str], str, str]:
    """
    Comprehensible, structured, strictly grounded OpenFDA / PDF RAG synthesis engine.
    Covers all 12 OpenFDA fields (including Purpose, Clinical Pharmacology, Pregnancy & Overdosage)
    with explicit [Source N] / PDF page provenance and original source language disclosure.
    """
    if not candidates:
        return INSUFFICIENT_INFO_CANONICAL, "No verified pharmaceutical documents matched your query.", "", "overview"

    lang = language if language in ("fr", "en", "ar") else "en"
    sec_titles = SECTION_LABELS[lang]

    q_norm = normalize_for_match(question)
    q_drugs = extract_drug_mentions(question)
    distinct_doc_brands = {normalize_for_match(_extract_candidate_brand(c)[0]) for c in candidates}
    is_comparison_question = (
        len(distinct_doc_brands) >= 2
        and (
            len(q_drugs) >= 2
            or any(kw in q_norm for kw in ("difference", "compar", "entre", "vs", "versus", "فرق"))
        )
    )
    if is_comparison_question:
        return _build_multi_drug_comparison_answer(candidates, lang)

    primary_doc = candidates[0].document
    brand_clean, generic_clean, openfda_set_id = _extract_candidate_brand(candidates[0])
    therapeutic_class = ""

    section_entries: Dict[str, List[Tuple[str, List[str]]]] = {}
    seen_fingerprints: Set[str] = set()

    for idx, cand in enumerate(candidates, start=1):
        default_sec_key = _canonical_section_key(cand.chunk.section_title)
        parsed_segments, parsed_meta = _parse_chunk_segments_and_meta(cand.chunk.content, default_sec_key)
        src_tag = _source_tag_for_candidate(idx, cand)

        if (not brand_clean or brand_clean == "Medication") and parsed_meta.get("brand_name"):
            brand_clean = _clean_short_label(parsed_meta["brand_name"]) or brand_clean
        if not generic_clean and parsed_meta.get("generic_name"):
            generic_clean = _clean_short_label(parsed_meta["generic_name"])
            if generic_clean.lower() == brand_clean.lower():
                generic_clean = ""
        if not openfda_set_id and parsed_meta.get("openfda_set_id"):
            openfda_set_id = _strip_dosage_tokens(parsed_meta["openfda_set_id"])
        if not therapeutic_class and parsed_meta.get("therapeutic_class"):
            therapeutic_class = _clean_short_label(parsed_meta["therapeutic_class"])

        for sec_key, prose in parsed_segments:
            fingerprint = re.sub(r"\W+", "", prose.lower())[:220]
            if fingerprint in seen_fingerprints:
                for existing_list in section_entries.values():
                    for pos, (existing_text, existing_srcs) in enumerate(existing_list):
                        if re.sub(r"\W+", "", existing_text.lower())[:220] == fingerprint:
                            if src_tag not in existing_srcs:
                                existing_srcs.append(src_tag)
                            existing_list[pos] = (existing_text, existing_srcs)
                continue
            seen_fingerprints.add(fingerprint)
            section_entries.setdefault(sec_key, []).append((prose, [src_tag]))

    detected_intents = detect_query_intents(question)
    if not detected_intents or "overview" in detected_intents or len(detected_intents) >= 2:
        primary_intent = "overview"
    else:
        primary_intent = detected_intents[0]

    med_display = f"{brand_clean} ({generic_clean})" if generic_clean else brand_clean
    lines: List[str] = [f"### {med_display}", ""]

    overview_items = section_entries.get("overview", [])
    indication_items = section_entries.get("indications", [])
    dci_part = f" (*{generic_clean}*)" if generic_clean else ""

    if primary_intent in ("overview", "indications") and (overview_items or indication_items):
        if overview_items:
            lead_prose, lead_srcs = overview_items[0]
            if len(overview_items) > 1:
                section_entries["overview"] = overview_items[1:]
            else:
                section_entries.pop("overview", None)
        else:
            lead_prose, lead_srcs = indication_items[0]
            if len(indication_items) > 1:
                section_entries["indications"] = indication_items[1:]
            else:
                section_entries.pop("indications", None)

        formatted_lead = _format_prose_with_citation(lead_prose, lead_srcs)
        if lang == "fr":
            fam_part = f" ({therapeutic_class})" if therapeutic_class else ""
            lines.append(f"**En résumé :** **{brand_clean}**{dci_part} est un médicament référencé{fam_part}. {formatted_lead}")
        elif lang == "ar":
            lines.append(f"**باختصار:** **{brand_clean}**{dci_part} — {formatted_lead}")
        else:
            fam_part = f" ({therapeutic_class})" if therapeutic_class else ""
            lines.append(f"**Summary:** **{brand_clean}**{dci_part} is an indexed medication{fam_part}. {formatted_lead}")
    else:
        topic_fr = {
            "posology": "la posologie et l'administration",
            "contraindications": "les contre-indications",
            "warnings": "les mises en garde et précautions",
            "interactions": "les interactions médicamenteuses",
            "side_effects": "les effets indésirables",
            "clinical_pharmacology": "la pharmacologie clinique et le mécanisme d'action",
            "pregnancy": "la grossesse et l'allaitement",
            "overdosage": "le surdosage",
            "indications": "les indications thérapeutiques",
        }.get(primary_intent, "ce médicament")
        topic_en = {
            "posology": "dosage and administration",
            "contraindications": "contraindications",
            "warnings": "warnings and precautions",
            "interactions": "drug interactions",
            "side_effects": "adverse reactions",
            "clinical_pharmacology": "clinical pharmacology and mechanism of action",
            "pregnancy": "pregnancy and lactation",
            "overdosage": "overdosage management",
            "indications": "approved indications",
        }.get(primary_intent, "this medication")

        if lang == "fr":
            lines.append(
                f"**En résumé :** Voici les données officielles indexées pour **{brand_clean}**{dci_part} concernant **{topic_fr}** :"
            )
        elif lang == "ar":
            lines.append(f"**باختصار:** إليك البيانات الموثقة في نشرة **{brand_clean}**{dci_part} بخصوص سؤالك:")
        else:
            lines.append(
                f"**Summary:** Below are the verified labeling statements for **{brand_clean}**{dci_part} regarding **{topic_en}**:"
            )

    canonical_order = [
        "indications",
        "overview",
        "posology",
        "contraindications",
        "warnings",
        "interactions",
        "side_effects",
        "clinical_pharmacology",
        "pregnancy",
        "overdosage",
        "composition",
        "storage",
    ]
    if len(detected_intents) >= 2 and "overview" not in detected_intents:
        allowed_for_query = set(detected_intents)
        ordered_keys = [k for k in detected_intents if k in canonical_order] + [
            k for k in canonical_order if k not in detected_intents
        ]
    elif primary_intent != "overview":
        focused_map = {
            "indications": {"indications", "overview"},
            "posology": {"posology"},
            "contraindications": {"contraindications"},
            "warnings": {"warnings", "contraindications"},
            "interactions": {"interactions"},
            "side_effects": {"side_effects"},
            "clinical_pharmacology": {"clinical_pharmacology", "overview"},
            "pregnancy": {"pregnancy", "contraindications", "warnings"},
            "overdosage": {"overdosage", "warnings"},
        }
        allowed_for_query = focused_map.get(primary_intent, {primary_intent})
        ordered_keys = [primary_intent] + [k for k in canonical_order if k != primary_intent]
    else:
        allowed_for_query = {
            "indications",
            "posology",
            "contraindications",
            "warnings",
            "interactions",
            "side_effects",
            "clinical_pharmacology",
            "pregnancy",
            "overdosage",
        }
        ordered_keys = list(canonical_order[:10])

    has_allowed_match = any(k in section_entries for k in allowed_for_query)

    rendered_sections = 0
    for sec_key in ordered_keys:
        items = section_entries.get(sec_key)
        if not items:
            continue
        if has_allowed_match and sec_key not in allowed_for_query:
            continue

        lines.append("")
        lines.append(f"#### {sec_titles.get(sec_key, sec_titles['indications'])}")
        for prose_block, src_list in items:
            formatted_block = _format_prose_with_citation(prose_block, src_list)
            if len(items) == 1:
                lines.append(formatted_block)
            else:
                lines.append(f"- {formatted_block}")
        rendered_sections += 1

    if rendered_sections == 0 and section_entries and primary_intent not in ("overview", "indications"):
        for sec_key in ordered_keys:
            items = section_entries.get(sec_key)
            if not items:
                continue
            lines.append("")
            lines.append(f"#### {sec_titles.get(sec_key, sec_titles['indications'])}")
            for prose_block, src_list in items:
                lines.append(_format_prose_with_citation(prose_block, src_list))

    set_id_note = f" | OpenFDA Set ID: `{openfda_set_id}`" if openfda_set_id else ""
    kb_badge = getattr(primary_doc, "kb_type", "openfda")
    orig_lang = str((primary_doc.extracted_metadata or {}).get("original_language") or primary_doc.language or "en")
    trans_note = get_translation_provenance_notice(lang, orig_lang, is_openfda=(kb_badge == "openfda"))

    lines.append("")
    if trans_note:
        lines.append(f"*{trans_note}*")
    if lang == "fr":
        lines.append(
            f"*Provenance : `{primary_doc.source_authority}` (KB: `{kb_badge}` | Langue source: `{orig_lang.upper()}`{set_id_note}) — "
            "les notices US OpenFDA peuvent différer des AMM marocaines (DMP Maroc).* "
        )
    elif lang == "ar":
        lines.append(
            f"*المصدر: `{primary_doc.source_authority}` (`{kb_badge}` | لغة الوثيقة الأصلية: `{orig_lang.upper()}`{set_id_note}) — "
            "قد تختلف بيانات OpenFDA الأمريكية عن التراخيص الوطنية بالمغرب (DMP).* "
        )
    else:
        lines.append(
            f"*Provenance: `{primary_doc.source_authority}` (KB: `{kb_badge}` | Source Language: `{orig_lang.upper()}`{set_id_note}) — "
            "US OpenFDA labeling may differ from Moroccan national marketing authorization (AMM / DMP).* "
        )

    missing_notice = None
    if primary_intent != "overview" and primary_intent not in section_entries:
        if lang == "fr":
            missing_notice = (
                f"La section spécifique « {sec_titles.get(primary_intent, primary_intent)} » n'est pas documentée séparément "
                "dans les extraits récupérés ; seules les sections officielles vérifiées sont présentées."
            )
        elif lang == "ar":
            missing_notice = (
                f"القسم المطلوب «{sec_titles.get(primary_intent, primary_intent)}» غير موثق بشكل منفصل في المقاطع المسترجعة؛ "
                "تم عرض الأقسام الرسمية المتاحة فقط."
            )
        else:
            missing_notice = (
                f"The specific '{sec_titles.get(primary_intent, primary_intent)}' section was not separately documented "
                "in the retrieved excerpts; only verified available label sections are shown."
            )
    elif len(candidates) == 1 and candidates[0].rerank_score < 0.40:
        missing_notice = (
            "Couverture documentaire partielle dans la base indexée."
            if lang == "fr"
            else ("تغطية جزئية في الوثائق المفهرسة." if lang == "ar" else "Partial documentary coverage in indexed repository.")
        )

    return "\n".join(lines), missing_notice, brand_clean, primary_intent


def generate_grounded_rag_answer_with_meta(
    question: str,
    rewritten_query: str,
    candidates: List[RetrievedChunkCandidate],
    conversation_history: List[Tuple[str, str]],
    language: str = "en",
) -> Tuple[str, Optional[str], List[str], str]:
    """
    Generate grounded RAG answer via Ollama Llama 3 (or configured LLM), seamlessly falling back
    to deterministic grounded extractive synthesis (`grounded_extractive_fallback (ollama offline)`)
    whenever Ollama is not running locally.
    """
    settings = get_settings()
    default_follow_ups = FOLLOW_UP_TEMPLATES.get(language, FOLLOW_UP_TEMPLATES["en"])

    if not candidates:
        return (
            INSUFFICIENT_INFO_CANONICAL,
            "Insufficient verified sources in database.",
            default_follow_ups,
            "insufficient_evidence_guardrail",
        )

    provider = discover_active_llm_provider()
    if provider is not None:
        try:
            from langchain_openai import ChatOpenAI

            llm = ChatOpenAI(
                api_key=provider.api_key,
                base_url=provider.base_url,
                model=provider.model_name,
                temperature=settings.LLM_TEMPERATURE,
                timeout=12,
                max_retries=0,
            )

            context_blocks = []
            for idx, cand in enumerate(candidates, start=1):
                doc = cand.document
                doc_meta = doc.extracted_metadata or {}
                set_id = doc_meta.get("openfda_set_id") or doc_meta.get("set_id") or "N/A"
                orig_lang = doc_meta.get("original_language") or doc.language or "en"
                context_blocks.append(
                    f"[Source {idx}] Document: {doc.title} | Authority: {doc.source_authority} | "
                    f"KB: {getattr(doc, 'kb_type', 'openfda')} | OriginalLang: {orig_lang} | OpenFDA SetID: {set_id} | "
                    f"Section: {cand.chunk.section_title} | Page: {cand.chunk.page_number}\n"
                    f"Excerpt:\n{cand.chunk.content}"
                )

            history_str = "\n".join(f"{role.upper()}: {msg}" for role, msg in conversation_history[-4:])
            target_lang = LANGUAGE_NAMES.get(language, "English")

            system_prompt = (
                "You are MediRAG, a rigorous pharmaceutical RAG assistant grounded strictly in official US OpenFDA "
                "drug notices and user-uploaded pharmaceutical PDFs.\n"
                f"Respond strictly in {target_lang} (matching the user's detected language).\n\n"
                "STRICT MEDICAL & GROUNDING RULES:\n"
                "1. Use ONLY facts explicitly present in the [Source N] excerpts. NEVER invent indications, dosages, "
                "contraindications, interactions, pharmacology, pregnancy guidance, or overdosage procedures.\n"
                "2. Keep exact numeric dosages and units verbatim from the sources (e.g., '500 mg', '1000 mg', '4 g').\n"
                "3. NEVER diagnose diseases, NEVER prescribe medications, NEVER recommend personalized dosages, and "
                "NEVER advise starting, stopping, or modifying a treatment.\n"
                "4. NEVER claim a drug interaction is safe simply because no interaction was returned; distinguish "
                "missing label documentation from confirmed absence of clinical risk.\n"
                "5. If translating/summarizing an English US FDA source into French or Arabic, note clearly that the "
                "original regulatory source is in English (US FDA) and never claim the source itself was non-English.\n"
                "6. Cite every factual claim inline as `[Source 1]`, `[Source 2]` (include page numbers `[Source 1, p. 2]` for uploaded PDFs).\n"
                "7. If the sources lack reliable evidence to answer the question, output exact canonical string: "
                f'"{INSUFFICIENT_INFO_CANONICAL}"\n'
                "8. Return valid JSON ONLY:\n"
                '{"answer": "markdown string with [Source N] citations", '
                '"missing_information_notice": "string if an asked aspect is missing from retrieved sources, else null", '
                '"follow_up_suggestions": ["question 1", "question 2", "question 3"]}'
            )

            user_prompt = (
                f"Conversation History:\n{history_str or 'None'}\n\n"
                f"Retrieved Verified Sources:\n"
                + "\n\n".join(context_blocks)
                + f"\n\nUser Question: {question}\nExpanded Search Intent: {rewritten_query}"
            )

            resp = llm.invoke([SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)])
            raw_content = (resp.content or "").strip()
            if raw_content.startswith("```"):
                raw_content = re.sub(r"^```(?:json)?\s*", "", raw_content, flags=re.IGNORECASE)
                raw_content = re.sub(r"\s*```$", "", raw_content)

            parsed = json.loads(raw_content)
            answer = (parsed.get("answer") or "").strip() or INSUFFICIENT_INFO_CANONICAL
            missing = parsed.get("missing_information_notice")
            suggestions = parsed.get("follow_up_suggestions")
            if not isinstance(suggestions, list) or not suggestions:
                suggestions = default_follow_ups

            if provider.provider_name == "ollama":
                clean_model = "llama3" if provider.model_name.lower().startswith("llama3") else provider.model_name
                mode_label = f"ollama:{clean_model}"
            else:
                mode_label = f"llm:{provider.provider_name}:{provider.model_name}"

            return (
                answer,
                missing,
                [str(s) for s in suggestions[:3]],
                mode_label,
            )
        except Exception as exc:
            err_lower = str(exc).lower()
            if any(
                fatal in err_lower
                for fatal in ("401", "403", "invalid_api_key", "insufficient_quota", "billing", "no credits", "decommissioned")
            ):
                key_tag = f"ollama:{provider.model_name}" if provider.provider_name == "ollama" else provider.api_key
                _DISABLED_PROVIDER_KEYS.add(key_tag)
            logger.warning(
                "LLM provider '%s' (%s) unavailable (%s); falling back to deterministic MediRAG grounded synthesis.",
                provider.provider_name,
                provider.model_name,
                exc,
            )

    answer, missing_notice, brand_clean, primary_intent = _build_extractive_grounded_answer(
        question, candidates, language
    )
    follow_ups = (
        _build_contextual_follow_ups(brand_clean, primary_intent, language)
        if brand_clean
        else default_follow_ups
    )
    return answer, missing_notice, follow_ups, "grounded_extractive_fallback (ollama offline)"


def generate_grounded_rag_answer(
    question: str,
    rewritten_query: str,
    candidates: List[RetrievedChunkCandidate],
    conversation_history: List[Tuple[str, str]],
    language: str = "en",
) -> Tuple[str, Optional[str], List[str]]:
    answer, missing, follow_ups, _ = generate_grounded_rag_answer_with_meta(
        question=question,
        rewritten_query=rewritten_query,
        candidates=candidates,
        conversation_history=conversation_history,
        language=language,
    )
    return answer, missing, follow_ups
