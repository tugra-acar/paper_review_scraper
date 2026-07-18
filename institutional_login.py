#!/usr/bin/env python3
"""One-time (or periodic — Shibboleth sessions expire, unlike the Google
login) manual setup: opens each major publisher's site in the persistent
Chrome profile so you can click through "Institutional Login" → Boğaziçi
Üniversitesi → kimlik.boun.edu.tr yourself. The resulting session cookies
are saved in the same chrome-profile/ used everywhere else, so later
automated runs (including headless) can reuse them via
pipeline/sources/pdf_fetch.py's download_via_browser() fallback.

Usage: python3 institutional_login.py
"""
from pipeline import browser

PUBLISHERS = [
    ("ACM Digital Library", "https://dl.acm.org/"),
    ("IEEE Xplore", "https://ieeexplore.ieee.org/"),
    ("APS / Physical Review", "https://journals.aps.org/"),
    ("ScienceDirect (Elsevier)", "https://www.sciencedirect.com/"),
    ("SpringerLink", "https://link.springer.com/"),
    ("Wiley Online Library", "https://onlinelibrary.wiley.com/"),
]

if __name__ == "__main__":
    driver = browser.make_driver(headless=False)
    try:
        print(
            "Her yayıncı için: sayfada 'Institutional Login' / 'Access through your "
            "institution' gibi bir bağlantı bul, 'Boğaziçi University' seç, "
            "kimlik.boun.edu.tr'de giriş yap. Bitirince terminale dönüp Enter'a bas.\n"
            "Erişimin olmayan bir yayıncıyı boşuna denemene gerek yok, Enter'a basıp geçebilirsin.\n"
        )
        for name, url in PUBLISHERS:
            driver.get(url)
            input(f"[{name}] {url} açıldı. Giriş yaptıysan (veya atlıyorsan) Enter'a bas...")
        print("Tamamlandı. Not: bu oturumlar Google'ınki gibi kalıcı değil, süresi dolabilir "
              "— PDF indirme hataları tekrar artarsa bu scripti yeniden çalıştır.")
    finally:
        driver.quit()
