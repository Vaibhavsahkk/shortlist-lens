"""Runtime limits and shared constants.

Only this module and ``ingest.py`` / ``main.py`` know about transport and
resource limits. The matching engine in ``app.engine`` is pure.
"""

from pathlib import Path

APP_NAME = "Shortlist Lens"
APP_VERSION = "1.0.0"
SCHEMA_VERSION = "1.0"
TAXONOMY_VERSION = "1.0"

BASE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = BASE_DIR.parent
STATIC_DIR = BASE_DIR / "static"

# Upload limits. They are deliberately modest: a resume is text, not a media file.
MAX_RESUME_BYTES = 5 * 1024 * 1024
MAX_PDF_PAGES = 25
MAX_JD_CHARS = 20_000
MIN_PDF_ALNUM = 30
MIN_CLAIM_LENGTH = 25
MAX_CLAIM_LENGTH = 240
MAX_CLAIMS = 8
MAX_EVIDENCE_SNIPPET = 160
SUMMARY_LIST_LIMIT = 165

ALLOWED_RESUME_SUFFIXES = {".pdf", ".txt"}
