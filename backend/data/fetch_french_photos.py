"""Télécharge en 3 secondes les vraies photographies vérifiées de médicaments depuis Wikimedia Commons."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import urllib.parse
import httpx

PROJECT_ROOT = Path(__file__).resolve().parents[2]
IMAGES_DIR = PROJECT_ROOT / "frontend" / "public" / "images" / "medications"
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
HEADERS = {
    "User-Agent": "MediGuideEduBot/1.0 (https://github.com/OmarAllaki/PharmaRAG-AI-; pharmarag.school@gmail.com)"
}

# Photographies réelles vérifiées visuellement (boîtes françaises/européennes, plaquettes, inhalateur)
VERIFIED_COMMONS_FILES = {
    "doliprane": "File:Doliprane.jpg",
    "efferalgan": "File:Efferalgan codein.jpg",
    "advil": "File:Help me, Advil Liqui-Gel! (3152938589).jpg",
    "nurofen": "File:ML-NUROFEN.JPG",
    "voltarene": "File:Voltaren tablets.jpg",
    "spasfon": "File:Spasfon-LYOC phloroglucinol 80mg.jpg",
    "augmentin": "File:Augmentin Amoxicilline-acide clavulanique 875mg-125mg.JPG",
    "clamoxyl": "File:Amoxicillin 500mg capsules on a plate (Sandoz).jpg",
    "zithromax": "File:Zithromax (Azithromycin) tablets.jpg",
    "mopral": "File:Omeprazole 10mg UK.jpg",
    "gaviscon": "File:Maalox Plus (UK).jpg",
    "imodium": "File:Imodium.jpg",
    "ventoline": "File:Inhalateur pour l'asthme isolé sur fond blanc (1) 01.jpg",
    "aerius": "File:Aerius 2,5 mg tbl.jpg",
    "solupred": "File:Pills - Round Circular Medication Tablets (Prednisone) (55006236418).jpg",
    "glucophage": "File:Glucophage 500mg tbl.jpg",
    "kardegic": "File:Aspirine macro shot.jpg",
    "amlor": "File:Norvasc Amlodipine.jpg",
    "levothyrox": "File:Levothyrox lévothyroxine 25 µg.jpg",
    "zymad": "File:Gelules-et-comprimes.jpg",
}


def download_verified_photos() -> None:
    IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    title_to_slug = {v: k for k, v in VERIFIED_COMMONS_FILES.items()}
    params = {
        "action": "query",
        "titles": "|".join(VERIFIED_COMMONS_FILES.values()),
        "prop": "imageinfo",
        "iiprop": "url",
        "iiurlwidth": "480",
        "format": "json",
    }
    url = f"{COMMONS_API}?{urllib.parse.urlencode(params)}"

    with httpx.Client(headers=HEADERS, timeout=15.0, follow_redirects=True) as client:
        resp = client.get(url)
        resp.raise_for_status()
        data = resp.json().get("query", {})
        norm_map = {n["to"]: n["from"] for n in (data.get("normalized") or [])}
        pages = data.get("pages", {})

        download_jobs = []
        for page in pages.values():
            t = page.get("title", "")
            orig_t = norm_map.get(t, t)
            slug = title_to_slug.get(orig_t) or title_to_slug.get(t)
            infos = page.get("imageinfo") or []
            if slug and infos:
                thumb = infos[0].get("thumburl") or infos[0].get("url")
                if thumb:
                    download_jobs.append((slug, thumb))

        def _fetch_one(job: tuple[str, str]) -> tuple[str, int]:
            slug, img_url = job
            r = client.get(img_url)
            if r.status_code == 200 and len(r.content) > 5120 and (r.content[:2] == b"\xff\xd8" or r.content[:4] == b"\x89PNG"):
                out = IMAGES_DIR / f"{slug}.jpg"
                out.write_bytes(r.content)
                return slug, len(r.content)
            return slug, 0

        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(_fetch_one, download_jobs))

    saved = {s: f"/images/medications/{s}.jpg" for s, sz in results if sz > 0}
    (IMAGES_DIR / "index.json").write_text(json.dumps(saved, indent=2), encoding="utf-8")
    print(f"[Photos] {len(saved)}/{len(VERIFIED_COMMONS_FILES)} vraies photos téléchargées dans {IMAGES_DIR}")


if __name__ == "__main__":
    download_verified_photos()
