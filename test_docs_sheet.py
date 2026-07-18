#!/usr/bin/env python3
"""One-off manual test: exercises the Docs+Sheets Google API flow with dummy
content, without waiting hours for a real paperreview.ai review.

Usage: python3 test_docs_sheet.py
"""
import config
from pipeline import google_docs_api, google_sheet_api

DUMMY_TITLE = "TEST_shortname_delete_me"
DUMMY_BODY = (
    "This is a dummy review body used to test Google Docs automation: "
    "narrow margins, paste, rename, share.\n\n"
    "Second paragraph to confirm paragraph breaks survive insertion."
)

if __name__ == "__main__":
    print("Creating test doc in Drive folder...")
    doc_link = google_docs_api.create_doc(DUMMY_TITLE, DUMMY_BODY, folder_url=config.DRIVE_FOLDER_URL)
    print("Doc created:", doc_link)

    print("Appending a test row to the ComputerEng tab...")
    row = [
        DUMMY_TITLE, 2026, "Dummy Title For Testing",
        "Test Author", "TestDomain", "test, dummy",
        "https://paperreview.ai/review?token=TEST", doc_link,
        config.REVIEWER_NAME,
    ]
    google_sheet_api.append_row("ComputerEng", row)
    print("Row appended. Check the Sheet + Doc, then delete the test row/doc by hand.")
