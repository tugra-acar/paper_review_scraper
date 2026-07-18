"""Appends one row to the target Google Sheet's domain tab via the real
Sheets API — replaces the earlier Selenium-based google_sheet_selenium.py.
"""
import re

import config
from google_auth import sheets_service

_SPREADSHEET_ID_RE = re.compile(r"/spreadsheets/d/([\w\-]+)")


def _spreadsheet_id_from_url(url=None):
    url = url or config.SHEET_URL
    m = _SPREADSHEET_ID_RE.search(url)
    if not m:
        raise ValueError(f"Could not extract a spreadsheet id from {url!r}")
    return m.group(1)


def append_row(tab_name, row_values, sheet_url=None):
    """row_values: list matching config.SHEET_HEADERS order."""
    sheets = sheets_service()
    spreadsheet_id = _spreadsheet_id_from_url(sheet_url)
    sheets.spreadsheets().values().append(
        spreadsheetId=spreadsheet_id,
        range=f"{tab_name}!A1",
        valueInputOption="USER_ENTERED",
        insertDataOption="INSERT_ROWS",
        body={"values": [row_values]},
    ).execute()


def build_row(record):
    """record: the dict stored in state.json for one paper, plus doc_link."""
    return [
        record["shortname"],
        record["year"],
        record["title"],
        record["first_author"],
        ", ".join(record["domain_labels"]),
        ", ".join(record["keywords"]),
        record["review_url"],
        record["doc_link"],
        config.REVIEWER_NAME,
    ]
