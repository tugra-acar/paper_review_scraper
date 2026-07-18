"""Personal/instance-specific settings — copy this file to local_settings.py
(gitignored, never committed) and fill in your own values.
"""

# email used for paperreview.ai submissions and as the OpenAlex API "mailto"
# courtesy identifier
SUBMIT_EMAIL = "you@example.com"
OPENALEX_MAILTO = "you@example.com"

# target Google Sheet (see README "Kurulum" for how to create it)
SHEET_URL = "https://docs.google.com/spreadsheets/d/XXXXXXXXXXXXXXXXXXXXX/edit"

# Drive folder where review Docs get created
DRIVE_FOLDER_URL = "https://drive.google.com/drive/folders/XXXXXXXXXXXXXXXXXXXXX"

# name written into the Sheet's "Reviewer" column for automation-added rows
REVIEWER_NAME = "Your Name"
