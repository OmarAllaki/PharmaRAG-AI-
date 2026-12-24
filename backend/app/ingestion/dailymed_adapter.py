"""Extensible NLM DailyMed SPL v2 Adapter and RxNorm Identifier Normalizer for MediRAG."""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional
import urllib.parse

import httpx

logger = logging.getLogger("medirag.dailymed")

DAILYMED_SPL_V2_URL = "https://dailymed.nlm.nih.gov/dailymed/services/v2/spls.json"
RXNAV_BASE_URL = "https://rxnav.nlm.nih.gov/REST"


class RxNormNormalizer:
    """Normalizes RxNorm RxCUI identifiers and builds NLM RxNav reference links."""

    @staticmethod
    def normalize_rxcui_list(raw_rxcuis: Any) -> List[str]:
        if not raw_rxcuis:
            return []
        items = raw_rxcuis if isinstance(raw_rxcuis, list) else [raw_rxcuis]
        cleaned: List[str] = []
        for item in items:
            token = str(item).strip()
            if token.isdigit() and token not in cleaned:
                cleaned.append(token)
        return cleaned

    @staticmethod
    def build_rxnav_url(rxcui: Optional[str]) -> Optional[str]:
        if not rxcui or not str(rxcui).strip().isdigit():
            return None
        return f"https://mor.nlm.nih.gov/RxNav/search?searchBy=RXCUI&searchTerm={str(rxcui).strip()}"


class DailyMedAdapter:
    """
    Adapter for the U.S. National Library of Medicine DailyMed REST API v2.
    Resolves SPL Set IDs, official monograph links, and cross-checks OpenFDA SPL metadata.
    """

    def __init__(self, base_url: str = DAILYMED_SPL_V2_URL, timeout_seconds: float = 12.0) -> None:
        self.base_url = base_url
        self.timeout_seconds = timeout_seconds

    @staticmethod
    def build_monograph_url(set_id: Optional[str]) -> Optional[str]:
        if not set_id or not str(set_id).strip():
            return None
        return f"https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid={str(set_id).strip()}"

    def search_spls(self, drug_name: str, page_size: int = 5, page: int = 1) -> List[Dict[str, Any]]:
        """Query live NLM DailyMed SPL directory by drug name."""
        if not drug_name or not drug_name.strip():
            return []
        params = {
            "drug_name": drug_name.strip(),
            "pagesize": max(1, min(int(page_size), 50)),
            "page": max(1, int(page)),
        }
        url = f"{self.base_url}?{urllib.parse.urlencode(params)}"
        try:
            with httpx.Client(timeout=self.timeout_seconds, follow_redirects=True) as client:
                resp = client.get(url, headers={"Accept": "application/json"})
                if resp.status_code != 200:
                    return []
                payload = resp.json()
                data = payload.get("data") or []
                return [
                    {
                        "set_id": entry.get("setid"),
                        "title": entry.get("title"),
                        "published_date": entry.get("published_date"),
                        "spl_version": entry.get("spl_version"),
                        "dailymed_url": self.build_monograph_url(entry.get("setid")),
                    }
                    for entry in data
                    if isinstance(entry, dict) and entry.get("setid")
                ]
        except httpx.HTTPError as exc:
            logger.warning("DailyMed SPL search unavailable for '%s': %s", drug_name, exc)
            return []


dailymed_adapter = DailyMedAdapter()
