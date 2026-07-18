"""Thin wrapper around the OpenAlex REST API (no auth key needed).

https://docs.openalex.org/
"""
import json
import re
import time
from datetime import date

import requests

import config
from sources import pdf_fetch

_BASE = "https://api.openalex.org"
_HEADERS = {"User-Agent": f"paper-review-automation (mailto:{config.OPENALEX_MAILTO})"}
_CONCEPT_ID_CACHE_FILE = config.CACHE_DIR / "concept_ids.json"

# OpenAlex indexes a lot of non-article noise (datasets, dissertations, and
# even mis-dated/junk preprints with future publication years) — restrict to
# real journal/conference articles with a sane publication date.
_QUALITY_FILTER = f"type:article,is_retracted:false,is_paratext:false,publication_year:<{date.today().year + 1}"


def _get(path, params, retries=3):
    params = dict(params)
    params["mailto"] = config.OPENALEX_MAILTO
    for attempt in range(retries):
        r = requests.get(f"{_BASE}{path}", params=params, headers=_HEADERS, timeout=30)
        if r.status_code == 429:
            time.sleep(5 * (attempt + 1))
            continue
        r.raise_for_status()
        return r.json()
    r.raise_for_status()


def _load_concept_cache():
    config.CACHE_DIR.mkdir(parents=True, exist_ok=True)
    if _CONCEPT_ID_CACHE_FILE.exists():
        return json.loads(_CONCEPT_ID_CACHE_FILE.read_text())
    return {}


def _save_concept_cache(cache):
    config.CACHE_DIR.mkdir(parents=True, exist_ok=True)
    _CONCEPT_ID_CACHE_FILE.write_text(json.dumps(cache, indent=2))


def resolve_concept_id(display_name):
    cache = _load_concept_cache()
    if display_name in cache:
        return cache[display_name]
    data = _get("/concepts", {"search": display_name, "per-page": 1})
    results = data.get("results", [])
    if not results:
        raise ValueError(f"No OpenAlex concept found for '{display_name}'")
    concept_id = results[0]["id"]
    cache[display_name] = concept_id
    _save_concept_cache(cache)
    return concept_id


def _strip_html(text):
    return re.sub(r"<[^>]+>", "", text or "").strip()


def _normalize(work, domain_labels):
    authorships = work.get("authorships") or []
    first_author = authorships[0]["author"]["display_name"] if authorships else "Unknown"
    best_oa = work.get("best_oa_location") or {}
    concepts = [c["display_name"] for c in (work.get("concepts") or [])[:8]]
    return {
        "openalex_id": work["id"],
        "doi": work.get("doi"),
        "title": _strip_html(work.get("display_name") or work.get("title") or ""),
        "year": work.get("publication_year"),
        "first_author": first_author,
        "cited_by_count": work.get("cited_by_count", 0),
        "domain_labels": domain_labels,
        "keywords": concepts,
        "pdf_url": best_oa.get("pdf_url"),
        "landing_page_url": best_oa.get("landing_page_url") or (work.get("primary_location") or {}).get("landing_page_url"),
    }


def _concept_filter(concept_ids):
    return "|".join(cid.rsplit("/", 1)[-1] for cid in concept_ids)


def _has_min_score(work, concept_ids):
    ids = {c["id"] for c in (work.get("concepts") or []) if c.get("score", 0) >= config.OPENALEX_CONCEPT_SCORE_MIN}
    return bool(ids & set(concept_ids))


def _has_reachable_pdf(work):
    best_oa = work.get("best_oa_location") or {}
    pdf_url = best_oa.get("pdf_url")
    if not pdf_url:
        return False
    return pdf_fetch.is_reachable({"pdf_url": pdf_url, "doi": work.get("doi")})


def _is_usable(work, concept_ids):
    if not work.get("authorships"):
        return False
    if not _has_min_score(work, concept_ids):
        return False
    if not _has_reachable_pdf(work):
        return False
    return True


def top_cited_by_concepts(concept_names, n, exclude_openalex_ids, domain_labels):
    concept_ids = [resolve_concept_id(name) for name in concept_names]
    filt = f"concepts.id:{_concept_filter(concept_ids)},{_QUALITY_FILTER}"
    out = []
    page = 1
    while len(out) < n and page <= 5:
        data = _get("/works", {
            "filter": filt,
            "sort": "cited_by_count:desc",
            "per-page": 50,
            "page": page,
        })
        results = data.get("results", [])
        if not results:
            break
        for w in results:
            if w["id"] in exclude_openalex_ids:
                continue
            if not _is_usable(w, concept_ids):
                continue
            out.append(_normalize(w, domain_labels))
            if len(out) >= n:
                break
        page += 1
    return out


def low_cited_sample_by_concepts(concept_names, n, max_citations, exclude_openalex_ids, domain_labels):
    concept_ids = [resolve_concept_id(name) for name in concept_names]
    filt = f"concepts.id:{_concept_filter(concept_ids)},cited_by_count:<{max_citations},{_QUALITY_FILTER}"
    data = _get("/works", {
        "filter": filt,
        "sort": "publication_date:desc",
        "per-page": 50,
    })
    out = []
    for w in data.get("results", []):
        if w["id"] in exclude_openalex_ids:
            continue
        if not _is_usable(w, concept_ids):
            continue
        out.append(_normalize(w, domain_labels))
        if len(out) >= n:
            break
    return out


def works_by_author_at_institution(author_name, n, exclude_openalex_ids, domain_labels, institution_id=None):
    institution_id = institution_id or config.BOGAZICI_OPENALEX_INSTITUTION_ID
    inst_short = institution_id.rsplit("/", 1)[-1]
    author_data = _get("/authors", {
        "search": author_name,
        "filter": f"affiliations.institution.id:{inst_short}",
        "per-page": 1,
    })
    authors = author_data.get("results", [])
    if not authors:
        return []
    author_id = authors[0]["id"].rsplit("/", 1)[-1]
    data = _get("/works", {
        "filter": f"authorships.author.id:{author_id}",
        "sort": "cited_by_count:desc",
        "per-page": 50,
    })
    out = []
    for w in data.get("results", []):
        if w["id"] in exclude_openalex_ids:
            continue
        if not _has_reachable_pdf(w):
            continue
        out.append(_normalize(w, domain_labels))
        if len(out) >= n:
            break
    return out
