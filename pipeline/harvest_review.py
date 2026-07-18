"""Polls a paperreview.ai review URL and, once the review is ready, extracts
its text content.

Confirmed via a real recon run (2026-07-11): the pending page's exact copy is
"View Your Review / Loading your review... / This may take a moment" (~370
chars) — short enough that the old length-only heuristic was fooled once
already, so pending-phrase matching is the primary signal now and the length
floor is just a backstop.
"""
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.by import By

from .browser import dump_debug, wait_for

_PENDING_PHRASES = [
    "loading your review",
    "this may take a moment",
    "still being generated",
    "still processing",
    "in progress",
    "please check back",
    "generating your review",
    "review is being prepared",
]

_MIN_READY_LENGTH = 800

# the rendered page wraps the actual review between nav chrome ("Upload
# Paper / View Review / Tech Overview / View Your Review") and a feedback
# widget ("We Value Your Feedback ...") — strip both, keep just the review.
_CONTENT_START_MARKER = "View Your Review"
_CONTENT_END_MARKER = "We Value Your Feedback"


def _looks_pending(page_text):
    lowered = page_text.lower()
    return any(p in lowered for p in _PENDING_PHRASES)


def _extract_review_content(text):
    start = text.find(_CONTENT_START_MARKER)
    if start != -1:
        text = text[start + len(_CONTENT_START_MARKER):]
    end = text.find(_CONTENT_END_MARKER)
    if end != -1:
        text = text[:end]
    return text.strip()


def _body_text(driver):
    try:
        return driver.find_element(By.TAG_NAME, "main").text
    except Exception:
        return driver.find_element(By.TAG_NAME, "body").text


def check_review(driver, review_url, render_wait=10):
    """Returns the review text if ready, or None if still pending.

    The page shows a "Loading your review..." spinner for a moment even when
    the underlying review IS ready (client-side fetch on mount) — so we wait
    up to `render_wait` seconds for that spinner to clear before deciding.
    If it's still there after that, the review itself is genuinely pending.
    """
    driver.get(review_url)

    try:
        wait_for(driver, lambda d: not _looks_pending(_body_text(d)), timeout=render_wait, poll_frequency=1)
    except TimeoutException:
        pass

    text = _body_text(driver)

    if _looks_pending(text) or len(text.strip()) < _MIN_READY_LENGTH:
        base = dump_debug(driver, "harvest_still_pending")
        print(f"Pending kabul edildi ({len(text.strip())} char), debug: {base}.*")
        return None
    return _extract_review_content(text)
