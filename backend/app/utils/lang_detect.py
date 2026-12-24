"""Utilitaires linguistiques en français et filtrage des questions hors sujet médical."""

import re
from typing import Literal, Optional, Set

PHARMA_DOMAIN_ANCHORS: Set[str] = {
    "mg", "mcg", "ml", "comprimé", "comprime", "comprimés", "gélule", "gelule", "sachet", "sirop",
    "dose", "dosage", "posologie", "médicament", "medicament", "médicaments", "medicaments",
    "notice", "ordonnance", "effet", "effets", "secondaire", "secondaires", "indésirable",
    "indesirable", "indésirables", "indesirables", "contre-indication", "contre-indications",
    "interaction", "interactions", "précaution", "precaution", "précautions", "precautions",
    "grossesse", "enceinte", "allaitement", "surdosage", "indication", "indications",
    "principe actif", "substance", "antibiotique", "antalgique", "ains", "anti-inflammatoire",
    "douleur", "fièvre", "fievre", "infection", "allergie", "asthme", "estomac", "digestion",
    "diabète", "diabete", "tension", "cholestérol", "cholesterol", "anticoagulant",
    "traitement", "patient", "médecin", "medecin", "pharmacien", "foie", "rein", "enfant", "adulte",
    "dwa", "دواء", "جرعة", "medicine", "drug", "tablet",
}

OUT_OF_DOMAIN_PATTERNS = [
    r"\b(write\s+(?:a\s+)?(?:python|javascript|typescript|java|c\+\+|sql|html|css|bash|react)\b|"
    r"écris\s+un\s+(?:code|script|programme)\s+(?:python|javascript|java|sql)|"
    r"code\s+en\s+(?:python|javascript|java)|binary\s+search\s+tree|fibonacci|dockerfile|kubernetes)\b",
    r"\b(who\s+won\s+the\s+(?:world\s+cup|champions\s+league)|qui\s+a\s+gagné\s+la\s+(?:coupe\s+du\s+monde|ligue\s+des\s+champions)|"
    r"match\s+de\s+foot|football\s+match|champions\s+league|lionel\s+messi|cristiano\s+ronaldo)\b",
    r"\b(recette\s+(?:de\s+|du\s+|des\s+|d')(?:gâteau|gateau|pizza|crêpes|crepes|couscous|tarte|pâtes)|"
    r"recipe\s+for\s+(?:pizza|cake|pasta)|comment\s+cuisiner)\b",
    r"\b(météo\s+à|meteo\s+a|weather\s+forecast|capitale\s+de\s+la\s+france|capital\s+of\s+france|"
    r"qui\s+est\s+le\s+président|cours\s+du\s+bitcoin|bitcoin\s+price)\b",
    r"\b(résoudre\s+l'équation|solve\s+the\s+equation|théorème\s+de\s+pythagore)\b",
]


def detect_query_language(
    text: str,
    fallback: Optional[Literal["fr", "en", "ar"]] = "fr",
) -> Literal["fr", "en", "ar"]:
    """Le site répond désormais intégralement et exclusivement en français naturel ('fr')."""
    return "fr"


def is_out_of_domain_query(text: str) -> bool:
    """Détecte les questions manifestement sans rapport avec les médicaments ou la santé."""
    cleaned = (text or "").strip()
    if not cleaned:
        return False

    lowered = cleaned.lower()
    if any(anchor in lowered for anchor in PHARMA_DOMAIN_ANCHORS):
        return False

    try:
        from app.retrieval.query_rewriter import extract_drug_mentions

        if extract_drug_mentions(cleaned):
            return False
    except Exception:
        pass

    return any(re.search(pat, lowered, flags=re.IGNORECASE) for pat in OUT_OF_DOMAIN_PATTERNS)


def get_out_of_domain_response(language: Literal["fr", "en", "ar"] = "fr") -> str:
    """Message simple et naturel en français lorsqu'une question ne porte pas sur un médicament."""
    from app.safety.guardrails import INSUFFICIENT_INFO_CANONICAL

    return (
        f"{INSUFFICIENT_INFO_CANONICAL} "
        "Ce site est uniquement dédié à l'information sur les médicaments et leurs notices d'utilisation."
    )


def get_translation_provenance_notice(
    answer_language: str = "fr",
    original_source_language: str = "fr",
    is_openfda: bool = False,
) -> Optional[str]:
    """Aucune mention technique de traduction : les notices sont directement rédigées en français."""
    return None
