"""Selenium flow to submit one PDF to paperreview.ai (Stanford Agentic Reviewer)
and capture the resulting review URL.

Confirmed via a real recon run (2026-07-11): after clicking "Submit for
Review" the form resets and shows a "Submission Successful!" panel with the
review token in `<code id="tokenDisplay">` (NOT a redirect, and NOT
necessarily a reliable email — the page itself warns "you may not receive
an email notification"). The token appears within seconds; the review
itself, per the page's own text, "can take hours or even longer" to finish
generating — confirming the submit/harvest split in the pipeline is the
right shape.
"""
import time

from selenium.common.exceptions import NoSuchElementException, TimeoutException
from selenium.webdriver.common.by import By

import config

from .browser import dump_debug, wait_for


class RateLimitExceeded(Exception):
    """paperreview.ai's own "Rate Limit Exceeded / Please try again later"
    panel — confirmed via a real recon run (2026-07-11) after 3 submissions
    within ~2 minutes. Distinct from a generic failure so callers can back
    off much longer instead of just retrying at the normal pace."""


def _rate_limited(driver):
    return "rate limit exceeded" in driver.find_element(By.TAG_NAME, "body").text.lower()


def _find_file_input(driver):
    return driver.find_element(By.CSS_SELECTOR, "input[type='file']")


def _find_email_input(driver):
    for by, sel in [
        (By.CSS_SELECTOR, "input[type='email']"),
        (By.CSS_SELECTOR, "input[name='email']"),
        (By.XPATH, "//input[contains(@placeholder, 'mail')]"),
    ]:
        try:
            return driver.find_element(by, sel)
        except NoSuchElementException:
            continue
    raise NoSuchElementException("Could not locate the email input on paperreview.ai — inspect the page and fix submit_review._find_email_input")


def _find_submit_button(driver):
    for by, sel in [
        (By.XPATH, "//button[@type='submit']"),
        (By.XPATH, "//button[contains(translate(text(), 'SUBMIT', 'submit'), 'submit')]"),
        (By.XPATH, "//button[contains(translate(text(), 'REVIEW', 'review'), 'review')]"),
    ]:
        try:
            return driver.find_element(by, sel)
        except NoSuchElementException:
            continue
    raise NoSuchElementException("Could not locate the submit button on paperreview.ai — inspect the page and fix submit_review._find_submit_button")


def _find_token_display(driver):
    return driver.find_element(By.ID, "tokenDisplay")


def submit_pdf(driver, pdf_path, email=None, timeout=30):
    """Uploads pdf_path + email, clicks submit, and returns the review URL
    built from the token shown in the post-submit confirmation panel.
    Raises TimeoutException if the confirmation panel never shows up
    (actual review generation happens later — that's harvest_review.py's job).
    On any failure, dumps a screenshot + page source under logs/debug/ so the
    flow can be fixed without needing a live browser session.
    """
    email = email or config.SUBMIT_EMAIL
    driver.get(config.PAPERREVIEW_URL)

    try:
        file_input = wait_for(driver, lambda d: _find_file_input(d), timeout=20)
        file_input.send_keys(str(pdf_path))

        email_input = _find_email_input(driver)
        email_input.clear()
        email_input.send_keys(email)
    except Exception:
        base = dump_debug(driver, "form_fill_failed")
        print(f"Form doldurma başarısız, debug dosyaları: {base}.*")
        raise

    submit_btn = _find_submit_button(driver)
    time.sleep(1)  # let any client-side file/email validation settle before clicking
    submit_btn.click()

    try:
        token_el = wait_for(driver, lambda d: _find_token_display(d), timeout=timeout)
        token = token_el.text.strip()
        if not token:
            raise TimeoutException("tokenDisplay element found but empty")
    except TimeoutException:
        base = dump_debug(driver, "token_timeout")
        if _rate_limited(driver):
            print(f"Rate limit'e takıldı, debug: {base}.*")
            raise RateLimitExceeded("paperreview.ai: Rate limit exceeded")
        print(f"Token {timeout}sn içinde görünmedi, debug dosyaları: {base}.*")
        raise

    base_url = config.PAPERREVIEW_URL.rstrip("/")
    return f"{base_url}/review?token={token}"
