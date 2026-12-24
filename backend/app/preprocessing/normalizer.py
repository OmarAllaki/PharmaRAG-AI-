"""Text normalization, SPL noise removal, and deduplication keys for US OpenFDA Drug Labels."""

from __future__ import annotations

import html
import re
from typing import Any, List, Optional

HTML_TAG_RE = re.compile(r"<[^>]+>")
SPL_HEADING_PREFIX_RE = re.compile(
    r"^\s*(?:\d+(?:\.\d+)?\s+)?(?:"
    r"INDICATIONS\s+AND\s+USAGE|"
    r"DOSAGE\s+AND\s+ADMINISTRATION|"
    r"CONTRAINDICATIONS|"
    r"WARNINGS\s+AND\s+PRECAUTIONS|"
    r"BOXED\s+WARNING|"
    r"WARNINGS|"
    r"PRECAUTIONS|"
    r"ADVERSE\s+REACTIONS|"
    r"DRUG\s+INTERACTIONS|"
    r"CLINICAL\s+PHARMACOLOGY|"
    r"MECHANISM\s+OF\s+ACTION|"
    r"PURPOSE|"
    r"USE\s+IN\s+SPECIFIC\s+POPULATIONS|"
    r"PREGNANCY(?:\s+OR\s+BREAST[- ]?FEEDING)?|"
    r"TERATOGENIC\s+EFFECTS|"
    r"OVERDOSAGE|"
    r"DOSAGE\s+FORMS\s+AND\s+STRENGTHS"
    r")\s*[:\-]?\s*",
    flags=re.IGNORECASE,
)
CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
TABLE_BORDER_RE = re.compile(r"[|+\-=]{4,}")
MULTI_SPACE_RE = re.compile(r"[ \t]{2,}")
MULTI_NEWLINE_RE = re.compile(r"\n{3,}")


def clean_drug_display_name(raw_name: Any) -> str:
    """Format uppercase OpenFDA brand/generic names cleanly while preserving clinical acronyms."""
    if raw_name is None:
        return ""
    if isinstance(raw_name, list):
        raw_name = raw_name[0] if raw_name else ""
    cleaned = re.sub(r"\s+", " ", str(raw_name).strip())
    if not cleaned:
        return ""
    if cleaned.isupper() or cleaned.islower():
        tokens = []
        keep_upper = {
            "XR", "ER", "SR", "CR", "DR", "IR", "XL", "LA", "HD", "HFA",
            "PM", "AM", "II", "III", "IV", "USP", "HCL", "OTC", "PF",
        }
        for tok in cleaned.split(" "):
            bare = tok.strip("(),/-")
            if bare.upper() in keep_upper:
                tokens.append(tok.upper().replace("HCL", "HCl"))
            else:
                tokens.append(tok.capitalize())
        cleaned = " ".join(tokens)
    return cleaned[:250]


def normalize_substance_key(name: str) -> str:
    """Canonical alphanumeric substance/brand key for deduplicating noisy OpenFDA SPL records."""
    lowered = re.sub(r"[^a-z0-9 ]+", " ", (name or "").lower())
    salt_words = {
        "hydrochloride", "hcl", "sodium", "potassium", "calcium", "magnesium",
        "besylate", "tartrate", "bitartrate", "sulfate", "phosphate", "succinate",
        "fumarate", "maleate", "mesylate", "acetate", "monohydrate", "dihydrate",
        "trihydrate", "anhydrous", "delayed", "release", "extended", "oral",
        "tablets", "tablet", "capsules", "capsule", "usp",
    }
    kept = [w for w in lowered.split() if w and w not in salt_words]
    return " ".join(kept[:4]) if kept else lowered.strip()


def format_effective_date(raw_date: Optional[str]) -> str:
    """Convert OpenFDA YYYYMMDD effective_time into ISO YYYY-MM-DD."""
    if not raw_date:
        return "2025-01-01"
    digits = re.sub(r"\D", "", str(raw_date))
    if len(digits) >= 8:
        return f"{digits[:4]}-{digits[4:6]}-{digits[6:8]}"
    if len(digits) == 6:
        return f"{digits[:4]}-{digits[4:6]}-01"
    return "2025-01-01"


def normalize_openfda_field(raw_value: Any, max_chars: int = 2400) -> str:
    """
    Clean verbatim OpenFDA SPL string or string-array field without inventing any clinical content.
    Handles variable string / list / nested structures and returns '' when missing.
    """
    if raw_value is None:
        return ""
    if isinstance(raw_value, list):
        flat_parts: List[str] = []
        for entry in raw_value:
            if isinstance(entry, list):
                flat_parts.extend(str(sub).strip() for sub in entry if sub is not None and str(sub).strip())
            elif entry is not None and str(entry).strip():
                flat_parts.append(str(entry).strip())
        text = "\n\n".join(flat_parts)
    elif isinstance(raw_value, dict):
        text = "\n".join(f"{k}: {v}" for k, v in raw_value.items() if v)
    else:
        text = str(raw_value).strip()

    if not text:
        return ""

    text = html.unescape(text)
    text = HTML_TAG_RE.sub(" ", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = CONTROL_CHARS_RE.sub(" ", text)
    text = TABLE_BORDER_RE.sub(" ", text)
    text = text.replace("•", "\n- ").replace("●", "\n- ")

    lines: List[str] = []
    for raw_line in text.splitlines():
        ln = MULTI_SPACE_RE.sub(" ", raw_line).strip()
        if ln:
            lines.append(ln)
    text = "\n".join(lines)
    text = SPL_HEADING_PREFIX_RE.sub("", text, count=1).strip()
    text = MULTI_NEWLINE_RE.sub("\n\n", text)

    if len(text) > max_chars:
        cutoff = text[:max_chars]
        last_period = max(cutoff.rfind(". "), cutoff.rfind(".\n"))
        if last_period > int(max_chars * 0.55):
            text = cutoff[: last_period + 1].strip()
        else:
            text = cutoff.rstrip() + "..."

    return text


def extract_pregnancy_from_populations(raw_populations: Any, max_chars: int = 2000) -> str:
    """Extract verbatim 8.1 Pregnancy subsection from use_in_specific_populations when standalone pregnancy field is absent."""
    full = normalize_openfda_field(raw_populations, max_chars=9000)
    if not full:
        return ""
    match = re.search(
        r"(?is)(\b8\.1\s+Pregnancy\b.+?)(?=\b8\.[2-9]\s+[A-Z]|\b(?:Lactation|Nursing\s+Mothers|Pediatric\s+Use|Geriatric\s+Use)\b|$)",
        full,
    )
    if match:
        extracted = SPL_HEADING_PREFIX_RE.sub("", match.group(1).strip()).strip()
        extracted = re.sub(r"^\s*8\.1\s*Pregnancy\s*[:\-]?\s*", "", extracted, flags=re.IGNORECASE).strip()
        return extracted[:max_chars]
    if "pregnan" in full.lower():
        return full[:max_chars]
    return ""
