#!/usr/bin/env python3
"""Stage B: for every 'pending_review' paper, check if paperreview.ai has
finished the review; if so, archive it into a Google Doc and log the row
into the Google Sheet, then mark the paper 'done' in state.json.

Usage:
    python3 run_harvest.py [--once] [--headless]

By default loops forever, sleeping config.HARVEST_POLL_INTERVAL between
passes over the pending queue. --once runs a single pass and exits (used by
orchestrator.py, which interleaves this with run_submit.py itself).
"""
import argparse
import logging
import sys
import time

import config
from pipeline import state
from run_submit import _session_is_dead


def _setup_logging():
    config.LOG_DIR.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[
            logging.FileHandler(config.LOG_DIR / "harvest.log"),
            logging.StreamHandler(sys.stdout),
        ],
    )


def harvest_once(driver):
    from pipeline import google_docs_api, google_sheet_api, harvest_review

    log = logging.getLogger(__name__)
    pending = state.pending_records()
    if not pending:
        log.info("No pending reviews to check.")
        return 0

    done_count = 0
    for oid, record in pending.items():
        try:
            text = harvest_review.check_review(driver, record["review_url"])
            if text is None:
                log.info("Still pending: %s", record["shortname"])
                continue

            state.update_review_ready(oid, text)

            doc_link = google_docs_api.create_doc(
                record["shortname"], text, folder_url=config.DRIVE_FOLDER_URL,
            )

            row = google_sheet_api.build_row({**record, "doc_link": doc_link})
            google_sheet_api.append_row(record["sheet_tab"], row)

            state.mark_done(oid, doc_link)
            done_count += 1
            log.info("DONE %s -> %s", record["shortname"], doc_link)

        except Exception as e:
            state.mark_harvest_failed(oid, e)
            log.exception("Harvest failed for %s", record.get("shortname"))
            if _session_is_dead(e):
                log.error("Chrome oturumu öldü (muhtemelen Mac uykuya geçti) — bu harvest turunu durduruyorum.")
                break

    return done_count


def main(once, headless):
    from pipeline import browser

    log = logging.getLogger(__name__)
    driver = browser.make_driver(headless=headless)
    try:
        while True:
            n = harvest_once(driver)
            log.info("Harvest pass complete: %d papers archived.", n)
            if once:
                break
            time.sleep(config.HARVEST_POLL_INTERVAL)
    finally:
        try:
            driver.quit()
        except Exception:
            pass


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--headless", action="store_true")
    args = parser.parse_args()

    _setup_logging()
    main(args.once, args.headless)
