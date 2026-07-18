"""Creates a Google Doc inside the target Drive folder via the real Docs +
Drive APIs: title, narrow (0.5in) margins, pasted review text, shared
"anyone with the link: viewer" — replaces the earlier Selenium-based
google_docs_selenium.py, which kept getting tripped up by Google Drive's
custom (Turkish-locale) dropdown menus not responding reliably to
programmatic clicks.
"""
import re

import config
from google_auth import docs_service, drive_service

_FOLDER_ID_RE = re.compile(r"/folders/([\w\-]+)")
_NARROW_MARGIN_PT = 36  # 0.5in


def _folder_id_from_url(url=None):
    url = url or config.DRIVE_FOLDER_URL
    m = _FOLDER_ID_RE.search(url)
    if not m:
        raise ValueError(f"Could not extract a Drive folder id from {url!r}")
    return m.group(1)


def create_doc(title, body_text, folder_url=None):
    docs = docs_service()
    drive = drive_service()
    folder_id = _folder_id_from_url(folder_url)

    doc = docs.documents().create(body={"title": title}).execute()
    doc_id = doc["documentId"]

    file = drive.files().get(fileId=doc_id, fields="parents").execute()
    previous_parents = ",".join(file.get("parents", []))
    drive.files().update(
        fileId=doc_id, addParents=folder_id, removeParents=previous_parents, fields="id, parents",
    ).execute()

    margin = {"magnitude": _NARROW_MARGIN_PT, "unit": "PT"}
    docs.documents().batchUpdate(
        documentId=doc_id,
        body={
            "requests": [
                {
                    "updateDocumentStyle": {
                        "documentStyle": {
                            "marginTop": margin, "marginBottom": margin,
                            "marginLeft": margin, "marginRight": margin,
                        },
                        "fields": "marginTop,marginBottom,marginLeft,marginRight",
                    }
                },
                {"insertText": {"location": {"index": 1}, "text": body_text}},
            ]
        },
    ).execute()

    drive.permissions().create(
        fileId=doc_id, body={"type": "anyone", "role": "reader"}, fields="id",
    ).execute()

    return f"https://docs.google.com/document/d/{doc_id}/edit?usp=sharing"
