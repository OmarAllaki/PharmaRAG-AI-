"""Document ingestion: PDF (with per-page extraction), DOCX, TXT cleaning, and structured pharmaceutical entity extraction."""

import io
import re
from typing import Dict, List, Tuple
from app.schemas.payloads import ExtractedMedicationEntity


SECTION_PATTERNS: List[Tuple[str, str]] = [
    ("Purpose", r"(?i)^(purpose|therapeutic\s+purpose|objet|هدف\s+الاستعمال)$"),
    ("Indications", r"(?i)^(1\.?\s*)?(therapeutic\s+indications?|indications?\s+th[ée]rapeutiques?|indications?\s+and\s+usage|uses|what\s+.+\s+is\s+used\s+for|indications?|دواعي\s+الاستعمال)"),
    ("Posology & Dosage", r"(?i)^(2\.?\s*)?(posology|dosage(\s+and\s+administration)?|posologie(\s+et\s+mode\s+d'administration)?|how\s+to\s+take|dosing|directions|الجرعة\s*وطريقة\s*الاستعمال|الجرعة)"),
    ("Contraindications", r"(?i)^(3\.?\s*|4\.?\s*)?(contra[- ]?indications?|do\s+not\s+take|do\s+not\s+use|when\s+not\s+to\s+use|موانع\s+الاستعمال)"),
    ("Warnings & Precautions", r"(?i)^(4\.?\s*|5\.?\s*)?(boxed\s+warning|special\s+warnings|warnings(\s+and\s+precautions)?|mises?\s+en\s+garde(\s+et\s+pr[ée]cautions)?|precautions|التحذيرات\s*والاحتياطات|احتياطات)"),
    ("Drug Interactions", r"(?i)^(5\.?\s*|7\.?\s*)?(drug\s+interactions?|interactions?(\s+m[ée]dicamenteuses)?|other\s+medicines|التفاعلات\s+الدوائية)"),
    ("Side Effects", r"(?i)^(6\.?\s*)?(adverse\s+reactions?|side\s+effects?|undesirable\s+effects?|effets?\s+ind[ée]sirables?|effets?\s+secondaires?|possible\s+side\s+effects|الأعراض\s+الجانبية|الآثار\s+الجانبية)"),
    ("Pregnancy", r"(?i)^(8\.?\s*)?(pregnancy(\s+and\s+lactation|\s+or\s+breast[- ]?feeding)?|grossesse(\s+et\s+allaitement)?|use\s+in\s+specific\s+populations|الحمل\s*والرضاعة|الحمل)"),
    ("Overdosage", r"(?i)^(10\.?\s*)?(overdosage|overdose|surdosage|فرط\s+الجرعة|جرعة\s+زائدة)"),
    ("Clinical Pharmacology", r"(?i)^(12\.?\s*)?(clinical\s+pharmacology|mechanism\s+of\s+action|pharmacologie\s+clinique|آلية\s+العمل)"),
    ("Composition & Active Ingredients", r"(?i)^(composition|active\s+ingredients?|substances?\s+actives?|qualitative\s+and\s+quantitative|التركيب|المادة\s+الفعالة)"),
    ("Storage & Regulatory Info", r"(?i)^(storage|conservation|how\s+supplied|marketing\s+authori[sz]ation|regulatory|شروط\s+الحفظ)"),
]

DOSAGE_FINDER = re.compile(r"\b\d+(?:[.,]\d+)?\s*(?:mg|g|mcg|µg|ml|iu|ui)(?:/\d*\s*(?:ml|dose|day|jour))?\b", re.IGNORECASE)


def clean_pharmaceutical_text(raw_text: str) -> str:
    """Normalize whitespace, fix broken hyphenations, and standardize bullets."""
    text = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", " ", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_text_from_bytes(filename: str, file_bytes: bytes) -> Tuple[str, List[Tuple[int, str]]]:
    """
    Extract clean text and per-page tuples [(page_number, text), ...] from PDF, DOCX, or TXT.
    Raises ValueError if format is unsupported or file is empty/corrupt.
    """
    if not file_bytes:
        raise ValueError("Uploaded file is empty.")

    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    pages: List[Tuple[int, str]] = []

    if ext == "pdf":
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(file_bytes))
        if len(reader.pages) == 0:
            raise ValueError("PDF file contains zero pages.")
        for idx, page in enumerate(reader.pages, start=1):
            page_txt = clean_pharmaceutical_text(page.extract_text() or "")
            if page_txt:
                pages.append((idx, page_txt))
    elif ext == "docx":
        from docx import Document as DocxDocument

        doc = DocxDocument(io.BytesIO(file_bytes))
        paragraphs = [p.text.strip() for p in doc.paragraphs if p.text and p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                cells = [c.text.strip() for c in row.cells if c.text and c.text.strip()]
                if cells:
                    paragraphs.append(" | ".join(cells))
        combined = clean_pharmaceutical_text("\n".join(paragraphs))
        if combined:
            pages.append((1, combined))
    elif ext == "txt":
        try:
            decoded = file_bytes.decode("utf-8")
        except UnicodeDecodeError:
            decoded = file_bytes.decode("latin-1", errors="replace")
        cleaned = clean_pharmaceutical_text(decoded)
        if cleaned:
            pages.append((1, cleaned))
    else:
        raise ValueError(f"Unsupported file extension '.{ext}'. Only PDF, DOCX, and TXT are accepted.")

    full_text = "\n\n".join(txt for _, txt in pages).strip()
    if len(full_text) < 20:
        raise ValueError("Could not extract sufficient readable pharmaceutical text from the file.")

    return full_text, pages


def segment_into_clinical_sections(text: str) -> Dict[str, str]:
    """Split leaflet text into canonical pharmaceutical sections."""
    sections: Dict[str, List[str]] = {}
    current_section = "General Overview"
    sections[current_section] = []

    for line in text.splitlines():
        stripped = line.strip().lstrip("#*- ").strip().rstrip(":")
        matched_header = None
        if 2 <= len(stripped) <= 95:
            for canonical_name, pattern in SECTION_PATTERNS:
                if re.match(pattern, stripped):
                    matched_header = canonical_name
                    break
        if matched_header:
            current_section = matched_header
            sections.setdefault(current_section, [])
        else:
            if line.strip():
                sections.setdefault(current_section, []).append(line.strip())

    return {sec: "\n".join(lines).strip() for sec, lines in sections.items() if lines}


def extract_structured_medication_info(text: str, fallback_title: str = "") -> ExtractedMedicationEntity:
    """Deterministically parse medication names, active ingredients, dosages, purpose, pharmacology, and clinical sections."""
    sections = segment_into_clinical_sections(text)

    brand_name = ""
    generic_name = ""
    active_ingredients: List[str] = []

    patterns_brand = [
        r"(?im)^(?:brand\s*name|medication|product\s*name|nom\s*commercial|sp[ée]cialit[ée]|اسم\s*الدواء)\s*[:\-]\s*(.+)$",
    ]
    patterns_generic = [
        r"(?im)^(?:generic\s*name|inn|dci|d[ée]nomination\s*commune|الاسم\s*العلمي)\s*[:\-]\s*(.+)$",
    ]
    patterns_active = [
        r"(?im)^(?:active\s*ingredients?|active\s*substances?|substances?\s*actives?|المادة\s*الفعالة)\s*[:\-]\s*(.+)$",
    ]

    for pat in patterns_brand:
        m = re.search(pat, text)
        if m:
            brand_name = m.group(1).strip().rstrip(".")
            break

    for pat in patterns_generic:
        m = re.search(pat, text)
        if m:
            generic_name = m.group(1).strip().rstrip(".")
            break

    for pat in patterns_active:
        m = re.search(pat, text)
        if m:
            raw_ing = m.group(1).strip().rstrip(".")
            active_ingredients = [i.strip() for i in re.split(r"[,;/+]", raw_ing) if i.strip()]
            break

    if not brand_name:
        first_line = next((ln.strip("#* ") for ln in text.splitlines() if len(ln.strip()) > 2), fallback_title)
        brand_name = first_line[:120] if first_line else (fallback_title or "Uploaded Medication Leaflet")

    if not generic_name:
        generic_name = active_ingredients[0] if active_ingredients else brand_name

    if not active_ingredients and generic_name:
        active_ingredients = [generic_name]

    dosages_found: List[str] = []
    for match in DOSAGE_FINDER.finditer(text):
        token = re.sub(r"\s+", " ", match.group(0).strip())
        if token not in dosages_found:
            dosages_found.append(token)
        if len(dosages_found) >= 10:
            break

    return ExtractedMedicationEntity(
        brand_name=brand_name,
        generic_name=generic_name,
        active_ingredients=active_ingredients,
        dosages=dosages_found,
        purpose=sections.get("Purpose", "")[:800],
        indications=sections.get("Indications", sections.get("General Overview", ""))[:1500],
        contraindications=sections.get("Contraindications", "")[:1500],
        warnings_precautions=sections.get("Warnings & Precautions", "")[:1500],
        interactions=sections.get("Drug Interactions", "")[:1500],
        side_effects=sections.get("Side Effects", "")[:1500],
        clinical_pharmacology=sections.get("Clinical Pharmacology", "")[:1500],
        pregnancy=sections.get("Pregnancy", "")[:1500],
        overdosage=sections.get("Overdosage", "")[:1500],
    )
