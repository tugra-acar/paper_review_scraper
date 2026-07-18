"""Shared Selenium driver factory + small wait/retry helpers.

Uses a persistent Chrome user-data-dir so a Google login done once (headed)
is reused on every later run, including headless ones.
"""
import time
from datetime import datetime, timezone

from selenium import webdriver
from selenium.common.exceptions import (
    StaleElementReferenceException,
    TimeoutException,
    WebDriverException,
)
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait

import config

DEBUG_DIR = config.BASE_DIR / "logs" / "debug"


def make_driver(headless=False, download_dir=None):
    config.CHROME_PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    opts = Options()
    opts.add_argument(f"--user-data-dir={config.CHROME_PROFILE_DIR}")
    opts.add_argument("--profile-directory=Default")
    opts.add_argument("--disable-blink-features=AutomationControlled")
    opts.add_argument("--window-size=1400,1000")
    if headless:
        opts.add_argument("--headless=new")
    if download_dir:
        download_dir.mkdir(parents=True, exist_ok=True)
        # publisher PDF links otherwise open in Chrome's built-in viewer tab
        # instead of downloading — force a real download to a known folder
        # so pdf_fetch.download_via_browser() can pick the file up.
        opts.add_experimental_option("prefs", {
            "download.default_directory": str(download_dir),
            "download.prompt_for_download": False,
            "download_restrictions": 0,
            "plugins.always_open_pdf_externally": True,
        })

    driver = webdriver.Chrome(options=opts)

    if download_dir:
        # prefs alone still trigger Chrome's native "this file type can be
        # dangerous" interstitial for extensionless download URLs (confirmed
        # via recon 2026-07-14: IEEE's getPDF.jsp) — that interstitial isn't
        # part of the page DOM, so Selenium can't click through it. Setting
        # download behavior via CDP directly is the documented way to make
        # Chromedriver itself authorize all downloads, bypassing that prompt.
        try:
            driver.execute_cdp_cmd("Page.setDownloadBehavior", {
                "behavior": "allow",
                "downloadPath": str(download_dir),
            })
        except Exception:
            pass

    return driver


def wait_for(driver, condition, timeout=30, poll_frequency=0.5):
    return WebDriverWait(driver, timeout, poll_frequency=poll_frequency).until(condition)


def retry(fn, attempts=3, delay=2, exceptions=(StaleElementReferenceException, TimeoutException, WebDriverException)):
    last_err = None
    for attempt in range(attempts):
        try:
            return fn()
        except exceptions as e:
            last_err = e
            time.sleep(delay * (attempt + 1))
    raise last_err


def dump_debug(driver, label):
    """Saves a screenshot + page source + current URL under logs/debug/ so a
    failure can be diagnosed without a live browser session."""
    DEBUG_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    base = DEBUG_DIR / f"{stamp}_{label}"
    try:
        driver.save_screenshot(str(base.with_suffix(".png")))
    except Exception:
        pass
    try:
        base.with_suffix(".html").write_text(driver.page_source, encoding="utf-8")
    except Exception:
        pass
    try:
        base.with_suffix(".url.txt").write_text(driver.current_url, encoding="utf-8")
    except Exception:
        pass
    return base


def ensure_google_login(driver):
    """Opens accounts.google.com so the user can log in once. Call this manually
    (headed) the first time the tool is set up; subsequent runs reuse the profile.
    """
    driver.get("https://accounts.google.com/")
    print("Chrome açıldı. Google hesabınla giriş yap, sonra bu terminale dönüp Enter'a bas.")
    input()
