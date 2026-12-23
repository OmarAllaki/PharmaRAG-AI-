"""Medication Search, Monograph Details, and Grounded Side-by-Side Comparison endpoints."""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload
from app.core.database import get_db
from app.models.entities import DocumentChunk, Medication
from app.safety.guardrails import detect_comparison_interactions, get_disclaimer
from app.schemas.payloads import (
    ComparisonDimension,
    MedicationCompareRequest,
    MedicationCompareResponse,
    MedicationResponse,
    SafetyFlag,
    SourceCitation,
)

router = APIRouter(prefix="/medications", tags=["Medications"])


@router.get("", response_model=List[MedicationResponse])
def search_medications(
    q: Optional[str] = Query(default=None, description="Search by brand name, generic name, or active ingredient"),
    authority: Optional[str] = Query(default=None, description="Filter by source authority (ANSM, EMA, FDA, WHO, MOROCCO_MOH)"),
    therapeutic_class: Optional[str] = Query(default=None),
    language: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[MedicationResponse]:
    query = db.query(Medication).options(joinedload(Medication.documents))

    if authority and authority.upper() != "ALL":
        query = query.filter(Medication.primary_source_authority == authority.upper())
    if therapeutic_class and therapeutic_class.lower() != "all":
        query = query.filter(Medication.therapeutic_class.ilike(f"%{therapeutic_class}%"))
    if language and language.lower() != "all":
        query = query.filter(Medication.language == language.lower())

    meds = query.order_by(Medication.brand_name.asc()).all()

    if q and q.strip():
        needle = q.strip().lower()
        filtered: List[Medication] = []
        for med in meds:
            haystack = " ".join(
                [
                    med.brand_name or "",
                    med.generic_name or "",
                    " ".join(med.active_ingredients or []),
                    med.therapeutic_class or "",
                    med.indications or "",
                ]
            ).lower()
            if needle in haystack:
                filtered.append(med)
        meds = filtered

    return [MedicationResponse.model_validate(m) for m in meds]


@router.get("/{medication_id}", response_model=MedicationResponse)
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


@router.post("/compare", response_model=MedicationCompareResponse)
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

    meds = (
        db.query(Medication)
        .options(joinedload(Medication.documents))
        .filter(Medication.id.in_(unique_ids))
        .all()
    )
    if len(meds) < 2:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="One or more requested medications could not be found.",
        )

    dim_labels = {
        "en": [
            ("Active Ingredients", lambda m: ", ".join(m.active_ingredients)),
            ("Therapeutic Class", lambda m: m.therapeutic_class),
            ("Indications", lambda m: m.indications),
            ("Contraindications", lambda m: m.contraindications),
            ("Known Side Effects", lambda m: m.side_effects),
            ("Warnings & Precautions", lambda m: m.warnings_precautions),
            ("Documented Drug Interactions", lambda m: m.interactions),
            ("Primary Official Source", lambda m: m.primary_source_authority),
        ],
        "fr": [
            ("Substances Actives", lambda m: ", ".join(m.active_ingredients)),
            ("Classe Thérapeutique", lambda m: m.therapeutic_class),
            ("Indications", lambda m: m.indications),
            ("Contraindications", lambda m: m.contraindications),
            ("Effets Indésirables Connus", lambda m: m.side_effects),
            ("Mises en Garde & Précautions", lambda m: m.warnings_precautions),
            ("Interactions Médicamenteuses", lambda m: m.interactions),
            ("Autorité Source", lambda m: m.primary_source_authority),
        ],
        "ar": [
            ("المواد الفعالة", lambda m: ", ".join(m.active_ingredients)),
            ("الفئة العلاجية", lambda m: m.therapeutic_class),
            ("دواعي الاستعمال", lambda m: m.indications),
            ("موانع الاستعمال", lambda m: m.contraindications),
            ("الأعراض الجانبية المعروفة", lambda m: m.side_effects),
            ("التحذيرات والاحتياطات", lambda m: m.warnings_precautions),
            ("التفاعلات الدوائية", lambda m: m.interactions),
            ("الهيئة المرجعية", lambda m: m.primary_source_authority),
        ],
    }

    selected_dims = dim_labels.get(payload.language, dim_labels["en"])
    matrix: List[ComparisonDimension] = []
    for label, extractor_fn in selected_dims:
        matrix.append(
            ComparisonDimension(
                dimension=label,
                values={f"{m.brand_name} ({m.generic_name})": extractor_fn(m) or "Not documented" for m in meds},
            )
        )

    med_blobs = [
        f"{m.brand_name} {m.generic_name} {' '.join(m.active_ingredients)} {m.interactions} {m.warnings_precautions}"
        for m in meds
    ]
    interaction_alert = detect_comparison_interactions(med_blobs)
    safety_flags: List[SafetyFlag] = []
    if interaction_alert:
        safety_flags.append(
            SafetyFlag(
                code="DRUG_INTERACTION_WARNING",
                severity="high",
                message=interaction_alert,
            )
        )

    # Collect grounded citations from each compared medication's indexed chunks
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

    names_joined = " vs. ".join(f"**{m.brand_name}** (*{m.generic_name}*)" for m in meds)
    synthesis_lines = [
        f"### Grounded Comparative Synthesis: {names_joined}",
        "",
    ]
    for m in meds:
        synthesis_lines.append(
            f"- **{m.brand_name} ({m.generic_name})** [`{m.primary_source_authority}`]: "
            f"Active substance(s): *{', '.join(m.active_ingredients)}* ({m.therapeutic_class}). "
            f"Primary indications: {m.indications[:220]} "
            f"Key contraindications: {m.contraindications[:200]}"
        )
    if interaction_alert:
        synthesis_lines.append("")
        synthesis_lines.append(f"> **Cross-Interaction Safety Alert**: {interaction_alert}")

    synthesis_lines.append("")
    synthesis_lines.append(
        "*Always consult a licensed physician or pharmacist before combining medications or switching therapies.*"
    )

    return MedicationCompareResponse(
        medications=[MedicationResponse.model_validate(m) for m in meds],
        matrix=matrix,
        ai_clinical_synthesis="\n".join(synthesis_lines),
        interaction_alert=interaction_alert,
        safety_flags=safety_flags,
        citations=citations,
        disclaimer=get_disclaimer(payload.language),
    )
