from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
CHROME_PROFILE_DIR = BASE_DIR / "chrome-profile"
STATE_FILE = BASE_DIR / "state" / "state.json"
LOG_DIR = BASE_DIR / "logs"
CACHE_DIR = BASE_DIR / "state" / "cache"

PAPERREVIEW_URL = "https://paperreview.ai/"

try:
    from local_settings import (
        DRIVE_FOLDER_URL,
        OPENALEX_MAILTO,
        REVIEWER_NAME,
        SHEET_URL,
        SUBMIT_EMAIL,
    )
except ImportError as e:
    raise ImportError(
        "local_settings.py bulunamadı — local_settings.example.py'yi "
        "local_settings.py olarak kopyalayıp kendi bilgilerinle doldur."
    ) from e

SHEET_HEADERS = [
    "ShortName", "Year", "Title", "First Author", "Domain Labels",
    "Keywords", "ReviewSystem LINK", "RAW ReviewContent ON GDRIVE", "Reviewer",
]

# domain key -> Sheet tab, OpenAlex concept display names to resolve+filter on,
# and the curated "Domain Labels" text to write into the sheet.
DOMAINS = {
    "communication_networking": {
        "sheet_tab": "ComputerEng",
        "concepts": ["Computer network", "Telecommunications"],
        "labels": ["ComputerEngineering", "Communications"],
    },
    "ai": {
        "sheet_tab": "ComputerEng",
        "concepts": ["Artificial intelligence"],
        "labels": ["ComputerEngineering", "ArtificialIntelligence"],
    },
    "mathematics": {
        "sheet_tab": "Mathematics",
        "concepts": ["Mathematics"],
        "labels": ["Mathematics"],
    },
    "physics": {
        "sheet_tab": "Physics",
        "concepts": ["Physics"],
        "labels": ["Physics"],
    },
    "material_science": {
        "sheet_tab": "Material Science",
        "concepts": ["Materials science"],
        "labels": ["MaterialScience"],
    },
    "chemistry": {
        "sheet_tab": "Chemistry",
        "concepts": ["Chemistry"],
        "labels": ["Chemistry"],
    },
}

BOGAZICI_CS_SHEET_TAB = "ComputerEng"
BOGAZICI_CS_FACULTY_URL = "https://cmpe.bogazici.edu.tr/people/faculty"
# resolved once via https://api.openalex.org/institutions?search=Boğaziçi University
BOGAZICI_OPENALEX_INSTITUTION_ID = "https://openalex.org/I4405392"

OPENALEX_CONCEPT_SCORE_MIN = 0.5

# roughly 1-in-N picks are deliberately low-cited instead of highly-cited
LOW_CITED_EVERY_N = 6
LOW_CITED_MAX_CITATIONS = 5

NIGHTLY_TARGET_PAPERS = 100

# pacing between paperreview.ai submissions (seconds). Testing (2026-07)
# showed anything close to ~2min between submissions reliably triggers
# paperreview.ai's own "Rate Limit Exceeded" panel after just 2-5 submits —
# even a 4-5min cadence isn't guaranteed to avoid it (the limit appears to be
# a cumulative per-IP quota over a longer window, not just "too fast").
SUBMIT_DELAY_MIN = 240
SUBMIT_DELAY_MAX = 300
# consecutive-failure backoff (generic errors, not rate-limit — see RATE_LIMIT_BACKOFF_SECONDS)
BACKOFF_BASE_SECONDS = 60
BACKOFF_MAX_SECONDS = 1800
MAX_CONSECUTIVE_FAILURES = 5
# cooldown after paperreview.ai's own rate-limit panel shows up
RATE_LIMIT_BACKOFF_SECONDS = 20 * 60

# harvest poll interval when run standalone (seconds)
HARVEST_POLL_INTERVAL = 15 * 60
