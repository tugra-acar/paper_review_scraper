"""Resolve and download an open-access PDF for a paper record produced by sources/openalex.py."""
import re
import time

import requests
from selenium.common.exceptions import NoSuchElementException
from selenium.webdriver.common.by import By

import config

# repository landing pages (institutional archives, DSpace, HAL, etc.) often
# don't link straight to a PDF — there's a "Download" button/link to click
# first. Confirmed via recon (2026-07-13): archive-ouverte.unige.ch works
# this way (savran2006EDI).
_LOWER = "translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz')"
_DOWNLOAD_LINK_XPATHS = [
    "//a[contains(@href, '.pdf')]",
    # `.` (string-value of the whole node) not `text()` — the visible label
    # is usually nested inside a <span> next to an icon, so a direct-child
    # text() match misses it (confirmed via recon, archive-ouverte.unige.ch).
    f"//a[contains({_LOWER}, 'download')]",
    f"//button[contains({_LOWER}, 'download')]",
    "//*[contains(translate(@aria-label, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'download')]",
]

_HEADERS = {"User-Agent": "paper-review-automation (mailto:%s)" % config.OPENALEX_MAILTO}
_MAX_BYTES = 10 * 1024 * 1024  # paperreview.ai's stated upload limit
_BLOCKED_STATUS_CODES = {401, 403}


def _unpaywall_pdf_url(doi):
    if not doi:
        return None
    doi_clean = doi.replace("https://doi.org/", "")
    r = requests.get(
        f"https://api.unpaywall.org/v2/{doi_clean}",
        params={"email": config.OPENALEX_MAILTO},
        timeout=20,
    )
    if r.status_code != 200:
        return None
    data = r.json()
    loc = data.get("best_oa_location") or {}
    return loc.get("url_for_pdf")


def resolve_pdf_url(paper):
    return paper.get("pdf_url") or _unpaywall_pdf_url(paper.get("doi"))


def probe_status(url, timeout=10):
    """'ok' (real PDF), 'blocked' (401/403 — worth retrying via an
    institutionally-authenticated browser), or 'dead' (404, timeout, wrong
    content-type — no point retrying)."""
    try:
        with requests.get(url, headers=_HEADERS, stream=True, timeout=timeout) as r:
            if r.status_code in _BLOCKED_STATUS_CODES:
                return "blocked"
            if r.status_code != 200:
                return "dead"
            content_type = r.headers.get("Content-Type", "")
            if "pdf" in content_type or url.lower().endswith(".pdf"):
                return "ok"
            return "dead"
    except requests.RequestException:
        return "dead"


def is_reachable(paper, timeout=10):
    """Cheap check used during candidate SELECTION (not download): flags
    candidates that are either downloadable outright or worth a browser-based
    institutional-login retry later, and filters out truly dead links so a
    submission slot isn't wasted on them."""
    url = resolve_pdf_url(paper)
    if not url:
        return False
    return probe_status(url, timeout=timeout) in ("ok", "blocked")


def _safe_filename(shortname):
    return re.sub(r"[^\w\-]", "_", shortname) + ".pdf"


def _wait_for_download(download_dir, before_files, timeout=30):
    deadline = time.time() + timeout
    while time.time() < deadline:
        current = set(download_dir.iterdir()) if download_dir.exists() else set()
        new_files = current - before_files
        finished = [f for f in new_files if f.suffix != ".crdownload"]
        if finished:
            return finished[0]
        time.sleep(1)
    return None


def _click_download_link(driver):
    """Best-effort: find and click something that looks like a PDF download
    link/button on a repository landing page. Returns True if it clicked
    something, False if nothing matched (not necessarily an error — some
    pages really do auto-download on navigation)."""
    for xpath in _DOWNLOAD_LINK_XPATHS:
        try:
            driver.find_element(By.XPATH, xpath).click()
            return True
        except NoSuchElementException:
            continue
    return False


def _accept_functional_cookie_gate(driver):
    """Deliberately narrow: only clicks a button whose *entire* label is
    exactly "allow" — not the broader "Allow cookies" banner (marketing/
    analytics consent), which we leave alone (decline-by-default for
    non-essential cookies). Confirmed via recon (2026-07-13,
    archive-ouverte.unige.ch): clicking Download can surface a separate,
    narrowly-scoped gate — "This feature is not available to users who
    refuse the 'Download token' cookie" — with just an "ALLOW" button, which
    is functionally required for the download itself, not tracking."""
    try:
        driver.find_element(
            By.XPATH,
            "//button[normalize-space(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'))='allow']",
        ).click()
        return True
    except NoSuchElementException:
        return False


def download_via_browser(driver, paper, shortname, dest_dir, download_scratch_dir, timeout=30):
    """Fallback for links that 403 a plain requests.get() (see probe_status)
    but might work through a real, institutionally-authenticated browser
    session — see README's "Kurumsal erişim" setup (Shibboleth SSO login done
    once per publisher in the persistent Chrome profile). Opens a new tab so
    it doesn't disturb whatever the driver's main tab is doing.

    Also handles repository landing pages that need a "Download" button
    clicked rather than downloading straight on navigation (see
    _DOWNLOAD_LINK_XPATHS)."""
    url = resolve_pdf_url(paper)
    if not url:
        return None

    download_scratch_dir.mkdir(parents=True, exist_ok=True)
    before = set(download_scratch_dir.iterdir())
    original_handle = driver.current_window_handle

    driver.switch_to.new_window("tab")
    try:
        driver.get(url)
        deadline = time.time() + timeout

        downloaded = _wait_for_download(download_scratch_dir, before, timeout=min(8, timeout))

        if not downloaded and _click_download_link(driver):
            downloaded = _wait_for_download(download_scratch_dir, before, timeout=min(5, max(0, deadline - time.time())))

        if not downloaded and _accept_functional_cookie_gate(driver):
            # the click above may have been swallowed by the cookie gate —
            # retry it now that the required cookie is set
            _click_download_link(driver)
            downloaded = _wait_for_download(download_scratch_dir, before, timeout=max(0, deadline - time.time()))

        if not downloaded:
            return None
        if downloaded.stat().st_size > _MAX_BYTES:
            downloaded.unlink(missing_ok=True)
            return None
        if downloaded.read_bytes()[:4] != b"%PDF":
            downloaded.unlink(missing_ok=True)
            return None

        dest_dir.mkdir(parents=True, exist_ok=True)
        dest_path = dest_dir / _safe_filename(shortname)
        downloaded.replace(dest_path)
        return dest_path
    finally:
        driver.close()
        driver.switch_to.window(original_handle)


def download(paper, shortname, dest_dir):
    url = resolve_pdf_url(paper)
    if not url:
        return None
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_path = dest_dir / _safe_filename(shortname)
    with requests.get(url, headers=_HEADERS, stream=True, timeout=60) as r:
        if r.status_code != 200:
            return None
        content_type = r.headers.get("Content-Type", "")
        if "pdf" not in content_type and not url.lower().endswith(".pdf"):
            return None
        size = 0
        with open(dest_path, "wb") as f:
            for chunk in r.iter_content(chunk_size=1 << 16):
                size += len(chunk)
                if size > _MAX_BYTES:
                    dest_path.unlink(missing_ok=True)
                    return None
                f.write(chunk)
    return dest_path
