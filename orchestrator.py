#!/usr/bin/env python3
"""Nightly entrypoint: interleaves Stage A (submit) and Stage B (harvest) on a
single shared Chrome session for a few hours, aiming for config.NIGHTLY_TARGET_PAPERS
submissions plus archiving whatever reviews come back ready in the meantime.

Usage:
    python3 orchestrator.py [--target 100] [--headless] [--hours 6]
"""
import argparse
import logging
import sys
import time

import config
import run_harvest
import run_submit
from pipeline import browser, paper_selection

SUBMIT_CHUNK = 10  # papers submitted per interleave round


def _setup_logging():
    config.LOG_DIR.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[
            logging.FileHandler(config.LOG_DIR / "orchestrator.log"),
            logging.StreamHandler(sys.stdout),
        ],
    )


def main(target, headless, hours):
    log = logging.getLogger(__name__)
    deadline = time.time() + hours * 3600

    papers = paper_selection.select_nightly_batch(target)
    log.info("Nightly batch: %d candidate papers, running for up to %.1fh", len(papers), hours)

    driver = browser.make_driver(headless=headless, download_dir=run_submit.DOWNLOAD_SCRATCH_DIR)
    total_submitted = 0
    try:
        i = 0
        while i < len(papers) and time.time() < deadline:
            chunk = papers[i:i + SUBMIT_CHUNK]
            submitted, stopped_early = run_submit.submit_batch_with_driver(driver, chunk)
            total_submitted += submitted
            i += len(chunk)

            done = run_harvest.harvest_once(driver)
            log.info(
                "Progress: %d/%d submitted so far, %d archived this pass",
                total_submitted, len(papers), done,
            )

            if stopped_early:
                log.error("Submit loop hit the consecutive-failure limit — pausing rest of tonight's run.")
                break

        # final harvest passes until deadline, in case reviews are still trickling in
        while time.time() < deadline:
            done = run_harvest.harvest_once(driver)
            if done == 0:
                break
            log.info("Extra harvest pass archived %d more papers", done)
    finally:
        try:
            driver.quit()
        except Exception:
            pass

    log.info("Orchestrator finished. Total submitted tonight: %d", total_submitted)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", type=int, default=config.NIGHTLY_TARGET_PAPERS)
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--hours", type=float, default=6.0)
    args = parser.parse_args()

    _setup_logging()
    main(args.target, args.headless, args.hours)
