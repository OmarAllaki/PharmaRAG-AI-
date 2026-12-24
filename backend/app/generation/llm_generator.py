"""Moteur de rédaction des réponses en français simple, clair et naturel à partir des notices de médicaments."""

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

logger = logging.getLogger("medirag.generator")

DEFAULT_FOLLOW_UPS_FR: List[str] = [
    "Quelles sont les contre-indications à connaître ?",
    "Comment prendre ce médicament et quelle est la dose habituelle ?",
    "Quels sont les principaux effets indésirables possibles ?",
]

FOLLOW_UP_TEMPLATES: Dict[str, List[str]] = {
    "fr": DEFAULT_FOLLOW_UPS_FR,
    "en": DEFAULT_FOLLOW_UPS_FR,
    "ar": DEFAULT_FOLLOW_UPS_FR,
}

SIMPLE_FRENCH_HEADINGS: Dict[str, str] = {
    "overview": "Présentation",
    "indications": "À quoi ça sert",
    "posology": "Comment le prendre",
    "contraindications": "Quand ne pas l'utiliser",
    "warnings": "Précautions importantes",
    "interactions": "Interactions avec d'autres médicaments",
    "side_effects": "Effets indésirables possibles",
    "clinical_pharmacology": "Mode d'action",
    "pregnancy": "Grossesse et allaitement",
    "overdosage": "En cas de surdosage",
    "composition": "Composition",
    "storage": "Conservation",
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
    ("brand_name", re.compile(r"(?i)^(?:brand\s*name|nom\s*commercial|sp[ée]cialit[ée]|m[ée]dicament|medication)\s*[:\-]\s*(.+)$")),
    ("generic_name", re.compile(r"(?i)^(?:generic\s*name|dci|inn|d[ée]nomination\s*commune|principe\s*actif)\s*[:\-]\s*(.+)$")),
    ("active_ingredients", re.compile(r"(?i)^(?:active\s*ingredients?|active\s*substances?|substances?\s*actives?)\s*[:\-]\s*(.+)$")),
    ("openfda_set_id", re.compile(r"(?i)^(?:openfda\s*(?:spl\s*)?set\s*id|fda\s*set\s*id|set\s*id|r[ée]f[ée]rence)\s*[:\-]\s*(.+)$")),
    ("therapeutic_class", re.compile(r"(?i)^(?:therapeutic\s*class|classe\s*th[ée]rapeutique|cat[ée]gorie)\s*[:\-]\s*(.+)$")),
    ("dosage_forms", re.compile(r"(?i)^(?:dosage\s*forms?|forme[s]?(?:\s*pharmaceutique[s]?|\s*et\s*dosages?)?)\s*[:\-]\s*(.+)$")),
    ("purpose", re.compile(r"(?i)^(?:purpose|objet|en\s*bref|r[ée]sum[ée]|pr[ée]sentation)\s*[:\-]\s*(.+)$")),
    ("mechanism", re.compile(r"(?i)^(?:what\s*it\s*does(?:\s*/\s*mechanism)?|mechanism(?:\s*of\s*action|\s*summary)?|m[ée]canisme(?:\s*d'action)?|mode\s*d'action)\s*[:\-]\s*(.+)$")),
]

INLINE_SECTION_HEADING_PATTERNS: List[Tuple[str, re.Pattern]] = [
    ("pregnancy", re.compile(r"(?i)^(?:8\.?\s*)?(?:grossesse(?:\s+et\s+allaitement)?|pregnancy(?:\s+and\s+lactation)?)\s*:?$")),
    ("overdosage", re.compile(r"(?i)^(?:10\.?\s*)?(?:surdosage|en\s+cas\s+de\s+surdosage|overdosage)\s*:?$")),
    ("clinical_pharmacology", re.compile(r"(?i)^(?:12\.?\s*)?(?:pharmacologie(?:\s+clinique)?|mode\s+d'action|m[ée]canisme\s+d'action|clinical\s+pharmacology)\s*:?$")),
    ("contraindications", re.compile(r"(?i)^(?:4\.?\s*|3\.?\s*)?(?:contre[- ]?indications?|quand\s+ne\s+pas\s+l'utiliser|ne\s+jamais\s+prendre|contraindications?)\s*:?$")),
    ("posology", re.compile(r"(?i)^(?:2\.?\s*)?(?:posologie(?:\s+et\s+mode\s+d'administration)?|comment\s+le\s+prendre|posology(?:\s*&\s*dosage)?|dosage(?:\s+and\s+administration)?)\s*:?$")),
    ("warnings", re.compile(r"(?i)^(?:5\.?\s*|4\.?\s*)?(?:pr[ée]cautions?(?:\s+d'emploi|\s+importantes)?|mises?\s+en\s+garde(?:\s+et\s+pr[ée]cautions)?|warnings?(?:\s*&\s*precautions?)?)\s*:?$")),
    ("interactions", re.compile(r"(?i)^(?:7\.?\s*|5\.?\s*)?(?:interactions?(?:\s+m[ée]dicamenteuses|\s+avec\s+d'autres\s+m[ée]dicaments)?|drug\s+interactions?)\s*:?$")),
    ("side_effects", re.compile(r"(?i)^(?:6\.?\s*)?(?:effets?\s+ind[ée]sirables?(?:\s+possibles)?|effets?\s+secondaires?|side\s+effects?|adverse\s+reactions?)\s*:?$")),
    ("indications", re.compile(r"(?i)^(?:1\.?\s*)?(?:indications?(?:\s+th[ée]rapeutiques)?|[àa]\s+quoi\s+(?:ça\s+sert|sert\s+ce\s+m[ée]dicament)|pr[ée]sentation)\s*:?$")),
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
        "ollama_status": "offline",
        "ollama_reachable": False,
        "ollama_model": configured_model,
        "ollama_base_url": base_url,
        "generation_mode": "notice_directe",
    }


def discover_active_llm_provider() -> Optional[DiscoveredLLMProvider]:
    settings = get_settings()
    preferred_provider = (os.environ.get("LLM_PROVIDER") or settings.LLM_PROVIDER or "ollama").strip().lower()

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

    return None


def _canonical_section_key(section_title: str) -> str:
    lowered = (section_title or "").lower()
    if "grossesse" in lowered or "allaitement" in lowered or "pregnancy" in lowered or "lactation" in lowered:
        return "pregnancy"
    if "surdosage" in lowered or "overdos" in lowered:
        return "overdosage"
    if "pharmacolog" in lowered or "mode d'action" in lowered:
        return "clinical_pharmacology"
    if "contre-indication" in lowered or "contraindication" in lowered:
        return "contraindications"
    if "posolog" in lowered or "dosage" in lowered or "comment le prendre" in lowered:
        return "posology"
    if "interaction" in lowered:
        return "interactions"
    if "précaution" in lowered or "precaution" in lowered or "warning" in lowered or "garde" in lowered:
        return "warnings"
    if "indésirable" in lowered or "indesirable" in lowered or "secondaire" in lowered or "side effect" in lowered or "adverse" in lowered:
        return "side_effects"
    if "indication" in lowered or "quoi ça sert" in lowered:
        return "indications"
    if "présentation" in lowered or "presentation" in lowered or "purpose" in lowered:
        return "overview"
    if "composition" in lowered or "ingredient" in lowered:
        return "composition"
    if "conservation" in lowered or "storage" in lowered:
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
                        prose_sentence = val if val.endswith((".", "!", "?")) else f"{val}."
                        segments.append(("overview", [prose_sentence]))
                matched_meta = True
                break
        if not matched_meta:
            cleaned_line = re.sub(
                r"(?i)^(?:indications?\s+th[ée]rapeutiques?|indications?\s+summary|indications?\s+principales?|[àa]\s+quoi\s+ça\s+sert)\s*:\s*",
                "",
                line,
            )
            current_lines.append(cleaned_line)

    if current_lines:
        segments.append((current_sec, current_lines))

    cleaned_segments: List[Tuple[str, str]] = []
    for sec_k, seg_lines in segments:
        joined = re.sub(r"\s{2,}", " ", " ".join(seg_lines).strip())
        if joined:
            cleaned_segments.append((sec_k, joined))

    return cleaned_segments, meta


def _clean_sentence(prose: str, page_note: Optional[int] = None) -> str:
    text = (prose or "").strip()
    if not text:
        return ""
    if text[-1] not in (".", "!", "?"):
        text = f"{text}."
    if page_note is not None and page_note >= 1:
        return f"{text} *(page {page_note})*"
    return text


def _build_contextual_follow_ups(brand_label: str, primary_intent: str) -> List[str]:
    med = brand_label or "ce médicament"
    pool = [
        ("indications", f"À quoi sert {med} ?"),
        ("posology", f"Comment prendre {med} et quelle est la dose habituelle ?"),
        ("contraindications", f"Dans quels cas ne faut-il pas prendre {med} ?"),
        ("interactions", f"Quelles sont les précautions et interactions avec {med} ?"),
        ("side_effects", f"Quels sont les effets indésirables possibles de {med} ?"),
    ]
    filtered = [q for key, q in pool if key != primary_intent]
    return filtered[:3]


def _extract_candidate_brand(cand: RetrievedChunkCandidate) -> Tuple[str, str]:
    doc_meta = cand.document.extracted_metadata or {}
    chunk_meta = cand.chunk.metadata_json or {}
    brand = str(chunk_meta.get("brand_name") or chunk_meta.get("medication_name") or doc_meta.get("brand_name") or "").strip()
    generic = str(chunk_meta.get("generic_name") or doc_meta.get("generic_name") or "").strip()
    if not brand and cand.document.title:
        brand = cand.document.title.split("—")[0].split("(")[0].strip()
    brand_clean = _clean_short_label(brand) or "Ce médicament"
    generic_clean = _clean_short_label(generic)
    if generic_clean.lower() == brand_clean.lower():
        generic_clean = ""
    return brand_clean, generic_clean


def _build_multi_drug_comparison_answer(
    candidates: List[RetrievedChunkCandidate],
) -> Tuple[str, Optional[str], str, str]:
    grouped: Dict[str, Dict[str, object]] = {}

    for cand in candidates:
        brand_clean, generic_clean = _extract_candidate_brand(cand)
        key = normalize_for_match(brand_clean)
        entry = grouped.setdefault(
            key,
            {"brand": brand_clean, "generic": generic_clean, "bullets": [], "seen": set()},
        )
        default_sec = _canonical_section_key(cand.chunk.section_title)
        segments, _ = _parse_chunk_segments_and_meta(cand.chunk.content, default_sec)
        is_pdf = getattr(cand.document, "kb_type", "openfda") == "uploaded_pdf"
        page_note = cand.chunk.page_number if is_pdf else None

        for sec_key, prose in segments:
            fp = re.sub(r"\W+", "", prose.lower())[:180]
            seen_set: Set[str] = entry["seen"]  # type: ignore[assignment]
            if fp in seen_set:
                continue
            seen_set.add(fp)
            bullets_list: List[str] = entry["bullets"]  # type: ignore[assignment]
            if len(bullets_list) < 3:
                label = SIMPLE_FRENCH_HEADINGS.get(sec_key, "Utilisation")
                bullets_list.append(f"- **{label}** : {_clean_sentence(prose, page_note)}")

    med_entries = list(grouped.values())
    names_title = " et ".join(str(e["brand"]) for e in med_entries[:3])
    lines: List[str] = [
        f"Voici les principales différences entre **{names_title}** d'après leurs notices :",
    ]

    for entry in med_entries[:3]:
        b_name = str(entry["brand"])
        g_name = str(entry["generic"])
        header = f"**{b_name}** ({g_name})" if g_name else f"**{b_name}**"
        lines.extend(["", header])
        bullets: List[str] = entry["bullets"]  # type: ignore[assignment]
        lines.extend(bullets)

    first_brand = str(med_entries[0]["brand"]) if med_entries else ""
    return "\n".join(lines), None, first_brand, "overview"


def _build_extractive_grounded_answer(
    question: str,
    candidates: List[RetrievedChunkCandidate],
) -> Tuple[str, Optional[str], str, str]:
    """
    Rédige une réponse simple, calme et naturelle en français à partir des notices récupérées,
    sans jargon technique, sans balises [Source 1] intrusives et sans tournures artificielles.
    """
    if not candidates:
        return (
            INSUFFICIENT_INFO_CANONICAL,
            "Aucune notice correspondante n'a été trouvée.",
            "",
            "overview",
        )

    q_norm = normalize_for_match(question)
    q_drugs = extract_drug_mentions(question)
    distinct_doc_brands = {normalize_for_match(_extract_candidate_brand(c)[0]) for c in candidates}
    is_comparison_question = (
        len(distinct_doc_brands) >= 2
        and (
            len(q_drugs) >= 2
            or any(kw in q_norm for kw in ("difference", "compar", "entre", "vs", "versus"))
        )
    )
    if is_comparison_question:
        return _build_multi_drug_comparison_answer(candidates)

    primary_doc = candidates[0].document
    is_pdf = getattr(primary_doc, "kb_type", "openfda") == "uploaded_pdf"
    brand_clean, generic_clean = _extract_candidate_brand(candidates[0])
    therapeutic_class = ""

    section_entries: Dict[str, List[Tuple[str, Optional[int]]]] = {}
    seen_fingerprints: Set[str] = set()

    for cand in candidates:
        default_sec_key = _canonical_section_key(cand.chunk.section_title)
        parsed_segments, parsed_meta = _parse_chunk_segments_and_meta(cand.chunk.content, default_sec_key)
        page_num = cand.chunk.page_number if getattr(cand.document, "kb_type", "openfda") == "uploaded_pdf" else None

        if (not brand_clean or brand_clean == "Ce médicament") and parsed_meta.get("brand_name"):
            brand_clean = _clean_short_label(parsed_meta["brand_name"]) or brand_clean
        if not generic_clean and parsed_meta.get("generic_name"):
            generic_clean = _clean_short_label(parsed_meta["generic_name"])
            if generic_clean.lower() == brand_clean.lower():
                generic_clean = ""
        if not therapeutic_class and parsed_meta.get("therapeutic_class"):
            therapeutic_class = _clean_short_label(parsed_meta["therapeutic_class"])

        for sec_key, prose in parsed_segments:
            fingerprint = re.sub(r"\W+", "", prose.lower())[:220]
            if fingerprint in seen_fingerprints:
                continue
            seen_fingerprints.add(fingerprint)
            section_entries.setdefault(sec_key, []).append((prose, page_num))

    detected_intents = detect_query_intents(question)
    if not detected_intents or "overview" in detected_intents or len(detected_intents) >= 2:
        primary_intent = "overview"
    else:
        primary_intent = detected_intents[0]

    dci_part = f" ({generic_clean})" if generic_clean else ""
    lines: List[str] = []

    overview_items = section_entries.get("overview", [])
    indication_items = section_entries.get("indications", [])

    if primary_intent in ("overview", "indications") and (indication_items or overview_items):
        if indication_items:
            lead_prose, lead_page = indication_items[0]
            if len(indication_items) > 1:
                section_entries["indications"] = indication_items[1:]
            else:
                section_entries.pop("indications", None)
        else:
            lead_prose, lead_page = overview_items[0]
            if len(overview_items) > 1:
                section_entries["overview"] = overview_items[1:]
            else:
                section_entries.pop("overview", None)

        lines.append(f"**{brand_clean}**{dci_part} : {_clean_sentence(lead_prose, lead_page)}")
    elif primary_intent in section_entries and section_entries[primary_intent]:
        # Réponse directe dès la première phrase sur le sujet précis demandé par l'utilisateur
        first_prose, first_page = section_entries[primary_intent][0]
        if len(section_entries[primary_intent]) > 1:
            section_entries[primary_intent] = section_entries[primary_intent][1:]
        else:
            section_entries.pop(primary_intent, None)
        lines.append(f"Concernant **{brand_clean}**{dci_part} : {_clean_sentence(first_prose, first_page)}")
    else:
        lines.append(f"Voici les informations figurant dans la notice de **{brand_clean}**{dci_part} :")

    canonical_order = [
        "indications",
        "overview",
        "posology",
        "contraindications",
        "warnings",
        "interactions",
        "side_effects",
        "pregnancy",
        "overdosage",
        "clinical_pharmacology",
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
            "interactions": {"interactions", "warnings"},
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
            "pregnancy",
        }
        ordered_keys = [
            "indications",
            "posology",
            "contraindications",
            "warnings",
            "interactions",
            "side_effects",
            "pregnancy",
        ]

    has_allowed_match = any(k in section_entries for k in allowed_for_query)

    for sec_key in ordered_keys:
        items = section_entries.get(sec_key)
        if not items:
            continue
        if has_allowed_match and sec_key not in allowed_for_query:
            continue

        lines.append("")
        lines.append(f"**{SIMPLE_FRENCH_HEADINGS.get(sec_key, 'Informations complémentaires')}**")
        for prose_block, page_num in items[:3]:
            formatted_block = _clean_sentence(prose_block, page_num)
            if len(items) == 1:
                lines.append(formatted_block)
            else:
                lines.append(f"- {formatted_block}")

    lines.append("")
    if is_pdf:
        pages_used = sorted({c.chunk.page_number for c in candidates if c.chunk.page_number >= 1})
        pages_txt = f" (page {', '.join(str(p) for p in pages_used)})" if len(pages_used) == 1 else (
            f" (pages {', '.join(str(p) for p in pages_used)})" if pages_used else ""
        )
        lines.append(f"*Source : Document PDF consulté — {primary_doc.title}{pages_txt}.*")
    else:
        lines.append(f"*Source : Notice de {brand_clean}.*")

    missing_notice = None
    if primary_intent != "overview" and not has_allowed_match and len(lines) <= 3:
        missing_notice = (
            f"La rubrique « {SIMPLE_FRENCH_HEADINGS.get(primary_intent, primary_intent)} » n'est pas détaillée séparément dans cette notice."
        )

    return "\n".join(lines), missing_notice, brand_clean, primary_intent


def generate_grounded_rag_answer_with_meta(
    question: str,
    rewritten_query: str,
    candidates: List[RetrievedChunkCandidate],
    conversation_history: List[Tuple[str, str]],
    language: str = "fr",
) -> Tuple[str, Optional[str], List[str], str]:
    """Génère une réponse 100% en français simple et naturel, ancrée dans les notices disponibles."""
    settings = get_settings()

    if not candidates:
        return (
            INSUFFICIENT_INFO_CANONICAL,
            "Aucune information correspondante trouvée dans les notices.",
            DEFAULT_FOLLOW_UPS_FR,
            "notice_introuvable",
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
                context_blocks.append(
                    f"Notice {idx} — {doc.title} | Rubrique : {cand.chunk.section_title} | Page : {cand.chunk.page_number}\n"
                    f"Texte :\n{cand.chunk.content}"
                )

            history_str = "\n".join(f"{role}: {msg}" for role, msg in conversation_history[-4:])

            system_prompt = (
                "Tu es un rédacteur d'information sur les médicaments qui s'exprime uniquement en français simple, "
                "clair, naturel et facile à comprendre par tout le monde.\n\n"
                "RÈGLES STRICTES :\n"
                "1. Utilise UNIQUEMENT les informations présentes dans les extraits de notices fournis. N'invente jamais rien.\n"
                "2. Conserve exactement les dosages chiffrés tels qu'écrits dans la notice (ex : 500 mg, 1000 mg, 4 g).\n"
                "3. Ne prescris jamais, ne pose aucun diagnostic et ne conseille jamais d'arrêter un traitement.\n"
                "4. N'utilise aucun mot anglais, aucun jargon informatique et aucune balise artificielle comme [Source 1].\n"
                "5. Commence directement par répondre clairement en 2 ou 3 phrases simples, puis ajoute si besoin des sous-titres "
                "courts en français (**À quoi ça sert**, **Comment le prendre**, **Précautions importantes**, **Effets indésirables possibles**).\n"
                "6. Si les extraits ne permettent pas de répondre, écris exactement : "
                f'"{INSUFFICIENT_INFO_CANONICAL}"\n'
                "7. Réponds uniquement au format JSON valide :\n"
                '{"answer": "texte clair en français", '
                '"missing_information_notice": "phrase simple si une précision manque dans la notice, sinon null", '
                '"follow_up_suggestions": ["question 1", "question 2", "question 3"]}'
            )

            user_prompt = (
                f"Historique récent :\n{history_str or 'Aucun'}\n\n"
                f"Extraits des notices :\n"
                + "\n\n".join(context_blocks)
                + f"\n\nQuestion de l'utilisateur : {question}"
            )

            resp = llm.invoke([SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)])
            raw_content = (resp.content or "").strip()
            if raw_content.startswith("```"):
                raw_content = re.sub(r"^```(?:json)?\s*", "", raw_content, flags=re.IGNORECASE)
                raw_content = re.sub(r"\s*```$", "", raw_content)

            parsed = json.loads(raw_content)
            answer = (parsed.get("answer") or "").strip() or INSUFFICIENT_INFO_CANONICAL
            answer = re.sub(r"\s*\[Source\s*\d+[^\]]*\]", "", answer)
            missing = parsed.get("missing_information_notice")
            suggestions = parsed.get("follow_up_suggestions")
            if not isinstance(suggestions, list) or not suggestions:
                suggestions = DEFAULT_FOLLOW_UPS_FR

            mode_label = f"ollama:{provider.model_name}" if provider.provider_name == "ollama" else f"llm:{provider.provider_name}"
            return answer, missing, [str(s) for s in suggestions[:3]], mode_label
        except Exception as exc:
            err_lower = str(exc).lower()
            if any(fatal in err_lower for fatal in ("401", "403", "invalid_api_key", "insufficient_quota", "billing", "no credits")):
                key_tag = f"ollama:{provider.model_name}" if provider.provider_name == "ollama" else provider.api_key
                _DISABLED_PROVIDER_KEYS.add(key_tag)
            logger.warning("LLM indisponible (%s); rédaction directe à partir de la notice.", exc)

    answer, missing_notice, brand_clean, primary_intent = _build_extractive_grounded_answer(question, candidates)
    follow_ups = _build_contextual_follow_ups(brand_clean, primary_intent) if brand_clean else DEFAULT_FOLLOW_UPS_FR
    return answer, missing_notice, follow_ups, "notice_directe"


def generate_grounded_rag_answer(
    question: str,
    rewritten_query: str,
    candidates: List[RetrievedChunkCandidate],
    conversation_history: List[Tuple[str, str]],
    language: str = "fr",
) -> Tuple[str, Optional[str], List[str]]:
    answer, missing, follow_ups, _ = generate_grounded_rag_answer_with_meta(
        question=question,
        rewritten_query=rewritten_query,
        candidates=candidates,
        conversation_history=conversation_history,
        language="fr",
    )
    return answer, missing, follow_ups
