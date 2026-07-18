"""Builds the nightly candidate list: Boğaziçi CmpE faculty papers + the 6
domain buckets, mostly highly-cited with an occasional low-cited pick,
deduped against everything already in state.json, with ShortNames assigned.
"""
import random

import config

from . import shortname, state
from .sources import bogazici_faculty, openalex

_MAX_PER_PROFESSOR_PER_BATCH = 3


def _assign_shortnames(papers, existing_shortnames):
    for p in papers:
        sn = shortname.generate(p["first_author"], p["year"], p["title"], existing=existing_shortnames)
        p["shortname"] = sn
        existing_shortnames.add(sn)
    return papers


def _bogazici_candidates(n, known_ids):
    """Round-robin across faculty (shuffled), at most 1 new paper per
    professor per pass, instead of draining whoever comes first in the
    scraped list — otherwise a single prolific professor (Lale Akarun
    happened to be first and has plenty of highly-cited open-access work)
    fills the whole bucket before anyone else is even tried."""
    names = list(bogazici_faculty.fetch_faculty_names())
    random.shuffle(names)

    out = []
    exclude = set(known_ids)
    for _pass in range(_MAX_PER_PROFESSOR_PER_BATCH):
        if len(out) >= n:
            break
        for name in names:
            if len(out) >= n:
                break
            try:
                papers = openalex.works_by_author_at_institution(
                    name, n=1, exclude_openalex_ids=exclude,
                    domain_labels=["ComputerEngineering", "Bogazici"],
                )
            except Exception:
                continue
            if papers:
                out.extend(papers)
                exclude.update(p["openalex_id"] for p in papers)
    return out[:n]


def _domain_candidates(domain_key, cfg, n, known_ids):
    concept_names = cfg["concepts"]
    labels = cfg["labels"]
    # only carve out a low-cited slot once the bucket is big enough that doing
    # so doesn't crowd out the highly-cited papers entirely (small `n` — e.g.
    # a --target below ~7*LOW_CITED_EVERY_N — just gets highly-cited picks).
    n_low = n // config.LOW_CITED_EVERY_N
    n_high = n - n_low

    high = openalex.top_cited_by_concepts(concept_names, n_high, known_ids, labels)
    low = []
    if n_low:
        low = openalex.low_cited_sample_by_concepts(
            concept_names, n_low, config.LOW_CITED_MAX_CITATIONS, known_ids, labels,
        )
    combined = high + low
    if len(combined) < n:
        # low-cited slot came up empty (thin pool) — backfill with more highly-cited
        extra = openalex.top_cited_by_concepts(
            concept_names, n - len(combined), known_ids | {p["openalex_id"] for p in combined}, labels,
        )
        combined += extra
    return combined[:n]


def select_nightly_batch(target_total=None):
    target_total = target_total or config.NIGHTLY_TARGET_PAPERS
    known_ids = state.blocking_ids()
    existing_shortnames = state.existing_shortnames()

    bucket_keys = ["bogazici"] + list(config.DOMAINS.keys())
    base, remainder = divmod(target_total, len(bucket_keys))
    # spread the leftover-from-integer-division across the first buckets instead
    # of just dropping it, so e.g. target=10 over 7 buckets asks for
    # [2,2,2,1,1,1,1] (=10) rather than 1 each (=7 max).
    bucket_sizes = {
        key: base + (1 if i < remainder else 0) for i, key in enumerate(bucket_keys)
    }

    candidates = []
    bogazici = _bogazici_candidates(bucket_sizes["bogazici"], known_ids)
    for p in bogazici:
        p["sheet_tab"] = config.BOGAZICI_CS_SHEET_TAB
    candidates.extend(bogazici)

    for domain_key, cfg in config.DOMAINS.items():
        domain_papers = _domain_candidates(domain_key, cfg, bucket_sizes[domain_key], known_ids)
        for p in domain_papers:
            p["sheet_tab"] = cfg["sheet_tab"]
        candidates.extend(domain_papers)

    _assign_shortnames(candidates, existing_shortnames)
    return candidates[:target_total]
