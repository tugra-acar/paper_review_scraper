#!/usr/bin/env python3
"""Stage A: pick papers, submit each PDF to paperreview.ai, stash the
resulting review URL as 'pending_review' in state.json.

Usage:
    python3 run_submit.py --dry-run [--target 100]
    python3 run_submit.py [--target 100] [--headless]
"""
import argparse
import logging
import random
import sys
import time

from selenium.common.exceptions import InvalidSessionIdException, WebDriverException

import config
from pipeline import paper_selection, state
from pipeline.sources import pdf_fetch


def _session_is_dead(exc):
    """Chrome/chromedriver itself died mid-run (confirmed cause, 2026-07-14:
    the Mac went to sleep during a rate-limit backoff and closed the
    browser) — distinct from a per-paper failure: every subsequent attempt
    would fail identically, so stop the batch instead of burning through
    every remaining paper as a false "submit_failed"."""
    if isinstance(exc, InvalidSessionIdException):
        return True
    if isinstance(exc, WebDriverException) and "session deleted" in str(exc).lower():
        return True
    return False

PDF_DIR = config.BASE_DIR / "pdfs"
DOWNLOAD_SCRATCH_DIR = config.BASE_DIR / "pdfs" / "_browser_downloads"


def _setup_logging():
    config.LOG_DIR.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[
            logging.FileHandler(config.LOG_DIR / "submit.log"),
            logging.StreamHandler(sys.stdout),
        ],
    )


def dry_run(target):
    papers = paper_selection.select_nightly_batch(target)
    print(f"\n{len(papers)} aday paper seçildi:\n")
    for p in papers:
        pdf_url = pdf_fetch.resolve_pdf_url(p)
        flag = "OK " if pdf_url else "NO-PDF"
        print(f"[{flag}] {p['shortname']:<24} {p['sheet_tab']:<16} ({p['year']}) {p['title'][:70]}")
    no_pdf_count = sum(1 for p in papers if not pdf_fetch.resolve_pdf_url(p))
    print(f"\nToplam {len(papers)}, PDF bulunamayan: {no_pdf_count}")


def _fetch_pdf(driver, p, log):
    """Plain requests download first; if the link 403/401s (vs. genuinely
    dead), retry through the real browser session in case it's carrying an
    institutional (Shibboleth) login — see README "Kurumsal erişim"."""
    pdf_path = pdf_fetch.download(p, p["shortname"], PDF_DIR)
    if pdf_path:
        return pdf_path

    url = pdf_fetch.resolve_pdf_url(p)
    if url and pdf_fetch.probe_status(url) == "blocked":
        log.info("Requests 403/401 aldı, kurumsal tarayıcı oturumuyla deneniyor: %s", p["shortname"])
        return pdf_fetch.download_via_browser(driver, p, p["shortname"], PDF_DIR, DOWNLOAD_SCRATCH_DIR)
    return None


def submit_batch_with_driver(driver, papers):
    """Submits `papers` using an already-created driver. Returns (submitted, stopped_early)."""
    from pipeline import submit_review

    log = logging.getLogger(__name__)
    consecutive_failures = 0
    submitted = 0

    for p in papers:
        if consecutive_failures >= config.MAX_CONSECUTIVE_FAILURES:
            log.error("Stopping: %d consecutive failures — possible rate-limit/block", consecutive_failures)
            return submitted, True

        oid = p["openalex_id"]
        try:
            pdf_path = _fetch_pdf(driver, p, log)
            if not pdf_path:
                state.mark_no_pdf(oid, p)
                log.info("SKIP no-pdf %s", p["shortname"])
                continue

            review_url = submit_review.submit_pdf(driver, pdf_path, email=config.SUBMIT_EMAIL)
            record = dict(p)
            record["review_url"] = review_url
            state.add_pending(oid, record)
            submitted += 1
            consecutive_failures = 0
            log.info("SUBMITTED %s -> %s", p["shortname"], review_url)

        except submit_review.RateLimitExceeded:
            state.mark_submit_failed(oid, p, "rate limit exceeded")
            log.warning(
                "RATE LIMITED after %d submits this run — sleeping %ds before retrying",
                submitted, config.RATE_LIMIT_BACKOFF_SECONDS,
            )
            time.sleep(config.RATE_LIMIT_BACKOFF_SECONDS)
            continue

        except Exception as e:
            state.mark_submit_failed(oid, p, e)
            log.exception("FAILED submit for %s", p.get("shortname"))
            if _session_is_dead(e):
                log.error("Chrome oturumu öldü (muhtemelen Mac uykuya geçti) — bu koşuyu durduruyorum.")
                return submitted, True
            consecutive_failures += 1
            time.sleep(min(config.BACKOFF_BASE_SECONDS * consecutive_failures, config.BACKOFF_MAX_SECONDS))
            continue

        time.sleep(random.uniform(config.SUBMIT_DELAY_MIN, config.SUBMIT_DELAY_MAX))

    return submitted, False


def run(target, headless):
    from pipeline import browser

    log = logging.getLogger(__name__)
    papers = paper_selection.select_nightly_batch(target)
    log.info("Selected %d candidate papers for tonight", len(papers))

    driver = browser.make_driver(headless=headless, download_dir=DOWNLOAD_SCRATCH_DIR)
    try:
        submitted, _ = submit_batch_with_driver(driver, papers)
    finally:
        try:
            driver.quit()
        except Exception:
            pass  # session may already be dead (e.g. Mac went to sleep) — nothing to clean up

    log.info("Done. Submitted %d/%d papers this run.", submitted, len(papers))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--target", type=int, default=config.NIGHTLY_TARGET_PAPERS)
    parser.add_argument("--headless", action="store_true")
    args = parser.parse_args()

    _setup_logging()
    if args.dry_run:
        dry_run(args.target)
    else:
        run(args.target, args.headless)
