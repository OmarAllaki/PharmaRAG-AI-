"""Paginated OpenFDA Drug Label Ingestion Pipeline fetching 220+ real US FDA drug notices into data/."""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from typing import Any, Dict, List, Optional, Tuple

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.ingestion.openfda_client import OPENFDA_LABEL_API_URL, OpenFDAClient, parse_openfda_record  # noqa: E402
from app.preprocessing.chunker import build_openfda_section_chunks  # noqa: E402
from app.preprocessing.normalizer import normalize_substance_key  # noqa: E402

RAW_OUTPUT_PATH = PROJECT_ROOT / "data" / "raw" / "openfda_raw_batch.json"
PROCESSED_OUTPUT_PATH = PROJECT_ROOT / "data" / "processed" / "openfda_medicines_200.json"
BACKEND_MIRROR_PATH = BACKEND_DIR / "data" / "openfda_labels.json"
EMBEDDINGS_MANIFEST_PATH = PROJECT_ROOT / "data" / "embeddings" / "index_manifest.json"

TARGET_COUNT = 225

# Priority anchor medicines (ensures all standard clinical & evaluation queries hit flagship FDA labels)
ANCHOR_MEDICINES: List[Tuple[str, str]] = [
    ("TYLENOL", "ACETAMINOPHEN"),
    ("ADVIL", "IBUPROFEN"),
    ("ALEVE", "NAPROXEN"),
    ("VOLTAREN", "DICLOFENAC SODIUM"),
    ("ASPIRIN", "ASPIRIN"),
    ("AMOXIL", "AMOXICILLIN"),
    ("AUGMENTIN", "AMOXICILLIN AND CLAVULANATE POTASSIUM"),
    ("ZITHROMAX", "AZITHROMYCIN"),
    ("CIPRO", "CIPROFLOXACIN"),
    ("VIBRAMYCIN", "DOXYCYCLINE HYCLATE"),
    ("FLAGYL", "METRONIDAZOLE"),
    ("KEFLEX", "CEPHALEXIN"),
    ("BACTRIM", "SULFAMETHOXAZOLE AND TRIMETHOPRIM"),
    ("PRILOSEC", "OMEPRAZOLE"),
    ("NEXIUM", "ESOMEPRAZOLE MAGNESIUM"),
    ("PROTONIX", "PANTOPRAZOLE SODIUM"),
    ("PEPCID", "FAMOTIDINE"),
    ("ZOFRAN", "ONDANSETRON"),
    ("IMODIUM", "LOPERAMIDE HYDROCHLORIDE"),
    ("GLUCOPHAGE", "METFORMIN HYDROCHLORIDE"),
    ("JARDIANCE", "EMPAGLIFLOZIN"),
    ("JANUVIA", "SITAGLIPTIN"),
    ("OZEMPIC", "SEMAGLUTIDE"),
    ("LANTUS", "INSULIN GLARGINE"),
    ("SYNTHROID", "LEVOTHYROXINE SODIUM"),
    ("LIPITOR", "ATORVASTATIN CALCIUM"),
    ("CRESTOR", "ROSUVASTATIN CALCIUM"),
    ("ZOCOR", "SIMVASTATIN"),
    ("NORVASC", "AMLODIPINE BESYLATE"),
    ("ZESTRIL", "LISINOPRIL"),
    ("COZAAR", "LOSARTAN POTASSIUM"),
    ("DIOVAN", "VALSARTAN"),
    ("LOPRESSOR", "METOPROLOL TARTRATE"),
    ("COREG", "CARVEDILOL"),
    ("PLAVIX", "CLOPIDOGREL BISULFATE"),
    ("ELIQUIS", "APIXABAN"),
    ("XARELTO", "RIVAROXABAN"),
    ("COUMADIN", "WARFARIN SODIUM"),
    ("LASIX", "FUROSEMIDE"),
    ("ALDACTONE", "SPIRONOLACTONE"),
    ("VENTOLIN", "ALBUTEROL SULFATE"),
    ("SINGULAIR", "MONTELUKAST SODIUM"),
    ("FLONASE", "FLUTICASONE PROPIONATE"),
    ("ZYRTEC", "CETIRIZINE HYDROCHLORIDE"),
    ("CLARITIN", "LORATADINE"),
    ("ALLEGRA", "FEXOFENADINE HYDROCHLORIDE"),
    ("DELTASONE", "PREDNISONE"),
    ("ZOLOFT", "SERTRALINE HYDROCHLORIDE"),
    ("LEXAPRO", "ESCITALOPRAM OXALATE"),
    ("PROZAC", "FLUOXETINE HYDROCHLORIDE"),
    ("XANAX", "ALPRAZOLAM"),
    ("LYRICA", "PREGABALIN"),
    ("NEURONTIN", "GABAPENTIN"),
    ("ULTRAM", "TRAMADOL HYDROCHLORIDE"),
    ("ZYLOPRIM", "ALLOPURINOL"),
    ("COLCRYS", "COLCHICINE"),
]

SCORE_FIELDS = (
    "purpose",
    "indications",
    "posology",
    "contraindications",
    "warnings_precautions",
    "side_effects",
    "interactions",
    "clinical_pharmacology",
    "pregnancy",
    "overdosage",
)


def _score_record(parsed: Dict[str, Any], generic_hint: str = "") -> int:
    score = sum(10 for f in SCORE_FIELDS if len((parsed.get(f) or "").strip()) >= 20)
    if generic_hint:
        gen_up = (parsed.get("generic_name") or "").upper()
        if generic_hint.upper() == gen_up or generic_hint.split()[0].upper() in gen_up:
            score += 15
    return score


def _fetch_anchor(
    client: OpenFDAClient,
    brand_hint: str,
    generic_hint: str,
    seen_sets: set[str],
    seen_brands: set[str],
    retrieved_at: str,
    raw_samples: List[Dict[str, Any]],
) -> Optional[Dict[str, Any]]:
    queries = [
        f'openfda.brand_name:"{brand_hint}"+AND+openfda.generic_name:"{generic_hint}"',
        f'openfda.brand_name:"{brand_hint}"',
        f'openfda.generic_name:"{generic_hint}"+AND+_exists_:contraindications+AND+_exists_:adverse_reactions',
        f'openfda.generic_name:"{generic_hint}"',
    ]
    best: Optional[Tuple[int, Dict[str, Any], Dict[str, Any]]] = None

    for q in queries:
        results = client.fetch_labels(query=q, limit=4, skip=0)
        for raw in results:
            parsed = parse_openfda_record(raw, retrieved_at=retrieved_at)
            if not parsed:
                continue
            set_id = parsed.get("openfda_set_id")
            b_low = parsed["brand_name"].strip().lower()
            if (set_id and set_id in seen_sets) or b_low in seen_brands:
                continue
            ing_list = parsed.get("active_ingredients") or []
            if "AND" not in generic_hint.upper() and len(ing_list) > 1:
                continue
            identity = f"{parsed['brand_name']} {parsed['generic_name']} {' '.join(ing_list)}".upper()
            if generic_hint.split()[0].upper() not in identity and brand_hint.upper() not in identity:
                continue
            sc = _score_record(parsed, generic_hint)
            if best is None or sc > best[0]:
                best = (sc, parsed, raw)
        if best is not None and best[0] >= 75:
            break

    if best is None:
        return None
    if len(raw_samples) < 25:
        raw_samples.append(best[2])
    return best[1]


def run_bulk_openfda_ingestion(target_count: int = TARGET_COUNT) -> List[Dict[str, Any]]:
    client = OpenFDAClient(polite_delay_seconds=0.18)
    retrieved_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    seen_sets: set[str] = set()
    seen_brands: set[str] = set()
    substance_counts: Counter[str] = Counter()
    collected: List[Dict[str, Any]] = []
    raw_samples: List[Dict[str, Any]] = []

    print(f"[MediRAG OpenFDA] Phase 1: Fetching {len(ANCHOR_MEDICINES)} flagship clinical drug labels...")
    for idx, (b_hint, g_hint) in enumerate(ANCHOR_MEDICINES, start=1):
        try:
            rec = _fetch_anchor(client, b_hint, g_hint, seen_sets, seen_brands, retrieved_at, raw_samples)
            if not rec:
                continue
            if rec.get("openfda_set_id"):
                seen_sets.add(rec["openfda_set_id"])
            seen_brands.add(rec["brand_name"].strip().lower())
            substance_counts[normalize_substance_key(rec["generic_name"])] += 1
            collected.append(rec)
            if idx % 10 == 0 or idx == len(ANCHOR_MEDICINES):
                print(f"  -> Progress: {len(collected)} flagship labels collected ({idx}/{len(ANCHOR_MEDICINES)} queried)")
        except Exception as exc:
            print(f"  [warn] Anchor {b_hint} skipped: {exc}")

    print(f"[MediRAG OpenFDA] Phase 2: Paginated bulk OpenFDA SPL sweep to reach {target_count}+ distinct medicines...")
    paginated_queries = [
        "_exists_:openfda.brand_name+AND+_exists_:openfda.generic_name+AND+_exists_:indications_and_usage+AND+_exists_:contraindications+AND+_exists_:drug_interactions",
        "_exists_:openfda.brand_name+AND+_exists_:openfda.generic_name+AND+_exists_:indications_and_usage+AND+_exists_:dosage_and_administration+AND+_exists_:adverse_reactions",
        "_exists_:openfda.brand_name+AND+_exists_:openfda.generic_name+AND+_exists_:purpose+AND+_exists_:warnings",
    ]

    for p_query in paginated_queries:
        if len(collected) >= target_count:
            break
        for skip_offset in range(0, 1200, 100):
            if len(collected) >= target_count:
                break
            batch = client.fetch_labels(query=p_query, limit=100, skip=skip_offset)
            if not batch:
                break
            added_in_page = 0
            for raw in batch:
                if len(collected) >= target_count + 15:
                    break
                parsed = parse_openfda_record(raw, retrieved_at=retrieved_at)
                if not parsed:
                    continue
                set_id = parsed.get("openfda_set_id")
                b_low = parsed["brand_name"].strip().lower()
                sub_key = normalize_substance_key(parsed["generic_name"])

                if (set_id and set_id in seen_sets) or b_low in seen_brands:
                    continue
                # Prevent duplicate repackagers of the same generic substance (max 2 brands per substance)
                if sub_key and substance_counts[sub_key] >= 2:
                    continue
                # Filter out non-pharmaceutical cosmetics/sunscreens/hand sanitizers
                b_gen_low = f"{b_low} {parsed['generic_name'].lower()}"
                if any(noise in b_gen_low for noise in ("sunscreen", "spf ", "sanitizer", "toothpaste", "antiperspirant", "shampoo", "dandruff")):
                    continue

                if set_id:
                    seen_sets.add(set_id)
                seen_brands.add(b_low)
                if sub_key:
                    substance_counts[sub_key] += 1
                collected.append(parsed)
                added_in_page += 1
                if len(raw_samples) < 30:
                    raw_samples.append(raw)

            print(f"  -> Page skip={skip_offset:4d}: +{added_in_page:2d} distinct medicines (total={len(collected)})")

    # Write data/raw/openfda_raw_batch.json
    RAW_OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    RAW_OUTPUT_PATH.write_text(
        json.dumps(
            {
                "source_api": OPENFDA_LABEL_API_URL,
                "retrieved_at": retrieved_at,
                "total_normalized_medicines": len(collected),
                "raw_sample_count": len(raw_samples),
                "results": raw_samples,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    # Write data/processed/openfda_medicines_200.json AND mirror to backend/data/openfda_labels.json
    PROCESSED_OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(collected, ensure_ascii=False, indent=2)
    PROCESSED_OUTPUT_PATH.write_text(serialized, encoding="utf-8")
    BACKEND_MIRROR_PATH.parent.mkdir(parents=True, exist_ok=True)
    BACKEND_MIRROR_PATH.write_text(serialized, encoding="utf-8")

    # Compute chunk & embedding manifest for data/embeddings/index_manifest.json
    section_counter: Counter[str] = Counter()
    total_chunks = 0
    for rec in collected:
        title = f"{rec['brand_name']} ({rec['generic_name']}) — US FDA Official Drug Label (SPL)"
        cks = build_openfda_section_chunks(rec, document_title=title, kb_type="openfda", max_chunks_per_section=1)
        total_chunks += len(cks)
        for c in cks:
            section_counter[c.section_title] += 1

    EMBEDDINGS_MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    EMBEDDINGS_MANIFEST_PATH.write_text(
        json.dumps(
            {
                "project": "MediRAG — AI Pharmaceutical Assistant",
                "source_authority": "OPENFDA_US",
                "source_api": OPENFDA_LABEL_API_URL,
                "generated_at": retrieved_at,
                "embedding_model": "BAAI/bge-m3",
                "reranker_model": "BAAI/bge-reranker-v2-m3",
                "embedding_dimension": 384,
                "total_medicines": len(collected),
                "total_chunks": total_chunks,
                "distinct_active_substances": len(substance_counts),
                "chunks_by_section": dict(section_counter),
                "processed_dataset_path": "data/processed/openfda_medicines_200.json",
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    print(
        f"\n[MediRAG OpenFDA] DONE! Saved {len(collected)} real OpenFDA medicines "
        f"({total_chunks} section chunks across {len(substance_counts)} substances) to {PROCESSED_OUTPUT_PATH}"
    )
    return collected


if __name__ == "__main__":
    run_bulk_openfda_ingestion()
