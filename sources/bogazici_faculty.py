"""Scrape Boğaziçi CmpE faculty names, cached locally (department page rarely changes)."""
import json

import requests
from bs4 import BeautifulSoup

import config

_CACHE_FILE = config.CACHE_DIR / "bogazici_faculty.json"


def fetch_faculty_names(force_refresh=False):
    if not force_refresh and _CACHE_FILE.exists():
        return json.loads(_CACHE_FILE.read_text())

    r = requests.get(config.BOGAZICI_CS_FACULTY_URL, headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")

    names = []
    seen = set()
    for h5 in soup.find_all("h5"):
        name = h5.get_text(strip=True)
        if name and name not in seen:
            seen.add(name)
            names.append(name)

    if not names:
        raise ValueError("Could not find any faculty names on the CmpE faculty page - site structure may have changed")

    config.CACHE_DIR.mkdir(parents=True, exist_ok=True)
    _CACHE_FILE.write_text(json.dumps(names, ensure_ascii=False, indent=2))
    return names
