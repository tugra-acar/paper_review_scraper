"""One-time OAuth flow for Drive/Docs/Sheets, then a cached token for every
later run (headless-safe — no browser UI needed after the first grant).

Setup (see README): download credentials.json from Google Cloud Console into
this folder, then run `python3 google_auth.py` once to grant access.
"""
import config
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

SCOPES = [
    "https://www.googleapis.com/auth/documents",
    "https://www.googleapis.com/auth/drive.file",
    "https://www.googleapis.com/auth/spreadsheets",
]

CREDENTIALS_FILE = config.BASE_DIR / "credentials.json"
TOKEN_FILE = config.BASE_DIR / "token.json"


def get_credentials():
    creds = None
    if TOKEN_FILE.exists():
        creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not CREDENTIALS_FILE.exists():
                raise FileNotFoundError(
                    f"{CREDENTIALS_FILE} yok — README'deki Google Cloud kurulum adımlarını izleyip "
                    "OAuth client JSON'ını buraya credentials.json olarak indir."
                )
            flow = InstalledAppFlow.from_client_secrets_file(str(CREDENTIALS_FILE), SCOPES)
            creds = flow.run_local_server(port=0)
        TOKEN_FILE.write_text(creds.to_json())

    return creds


def docs_service():
    return build("docs", "v1", credentials=get_credentials())


def drive_service():
    return build("drive", "v3", credentials=get_credentials())


def sheets_service():
    return build("sheets", "v4", credentials=get_credentials())


if __name__ == "__main__":
    get_credentials()
    print("Google yetkilendirmesi tamam, token kaydedildi:", TOKEN_FILE)
