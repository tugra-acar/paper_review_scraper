#!/usr/bin/env python3
"""One-time setup: opens a headed Chrome using the persistent profile dir so
you can log into your Google account by hand. Every later run (including
headless ones via orchestrator.py/launchd) reuses this same profile/cookies.

Usage: python3 first_login.py
"""
import config
from pipeline import browser

if __name__ == "__main__":
    driver = browser.make_driver(headless=False)
    try:
        browser.ensure_google_login(driver)
        print("Giriş tamamlandı, profil kaydedildi:", config.CHROME_PROFILE_DIR)
    finally:
        driver.quit()
