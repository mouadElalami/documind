"""Central configuration: folders and settings.

Every value can be overridden with an environment variable or a `.env` file
placed in the project root (see `.env.example`).
"""
from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv(path: Path) -> None:
    """Tiny .env reader (KEY=VALUE per line), so no extra dependency is needed."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_dotenv(BASE_DIR / ".env")

# ------------------------------------------------------------------ folders
DATA_DIR = Path(os.getenv("DOCUMIND_DATA_DIR", BASE_DIR / "data"))
RAW_DIR = DATA_DIR / "raw"              # original datasets (FATURA...), never modified
INTERIM_DIR = DATA_DIR / "interim"      # OCR cache, can be deleted at any time
PROCESSED_DIR = DATA_DIR / "processed"  # corpus ready for training (OCR words + labels)
TOY_DIR = DATA_DIR / "toy"              # tiny fake dataset to test the pipeline
OCR_CACHE_DIR = INTERIM_DIR / "ocr_cache"
CORPUS_PATH = PROCESSED_DIR / "corpus.jsonl"

MODELS_DIR = Path(os.getenv("DOCUMIND_MODELS_DIR", BASE_DIR / "models"))
REPORTS_DIR = Path(os.getenv("DOCUMIND_REPORTS_DIR", BASE_DIR / "reports"))

# ---------------------------------------------------------------------- OCR
# Windows example: C:\Program Files\Tesseract-OCR\tesseract.exe
TESSERACT_CMD = os.getenv("TESSERACT_CMD")
# Language packs carried by the project (tessdata/eng.traineddata, fra.traineddata, ...). When the folder has them, Tesseract
# reads them instead of the ones installed system-wide, so a language pack can be added without touching the Tesseract install.
# TESSDATA_PREFIX is the tessdata FOLDER itself for Tesseract 5. An existing TESSDATA_PREFIX in the environment wins.
TESSDATA_DIR = Path(os.getenv("DOCUMIND_TESSDATA_DIR", BASE_DIR / "tessdata"))
if (TESSDATA_DIR / "eng.traineddata").exists():
    os.environ.setdefault("TESSDATA_PREFIX", str(TESSDATA_DIR))
# Default "eng+fra": English and French documents are both read (Tesseract picks the best language word by word, so a French
# invoice is no longer read with the English model only, which garbles or drops the accented words and the French labels).
# Both .traineddata files must be installed with Tesseract; a missing one is skipped with a warning (see ocr/engine.py).
# Arabic: add "ara" (OCR_LANG=eng+fra+ara). Each extra language makes the OCR a little slower.
OCR_LANG = os.getenv("OCR_LANG", "eng+fra")
# 6 = one uniform block of text, 11 = sparse text. Try both on your own documents.
OCR_PSM = int(os.getenv("OCR_PSM", "6"))

# ---------------------------------------------------------------- model / API
BACKGROUND_LABEL = "O"          # words that belong to no annotated field
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "20"))          # per file (API and Streamlit page)
# Limits that stop one request from exhausting the server (see documind/preprocessing/limits.py): over them -> HTTP 413.
MAX_BATCH_FILES = int(os.getenv("MAX_BATCH_FILES", "20"))       # files in one /extract/batch call
MAX_PDF_PAGES = int(os.getenv("MAX_PDF_PAGES", "20"))           # pages in one PDF, checked before any page is rendered
# Pixels in one picture or one rendered PDF page (50 MP: a 48 MP phone photo, or an A2 page at 300 dpi, still fit).
MAX_IMAGE_PIXELS = int(os.getenv("MAX_IMAGE_PIXELS", "50000000"))
# OpenCV's own decoder cap (default about 1 gigapixel), aligned with ours for any image Pillow cannot pre-check.
os.environ.setdefault("OPENCV_IO_MAX_IMAGE_PIXELS", str(MAX_IMAGE_PIXELS))
# Extractions the API runs at the same time (each one is CPU-heavy OCR); requests over the cap wait their turn.
MAX_CONCURRENT_EXTRACTIONS = int(os.getenv("MAX_CONCURRENT_EXTRACTIONS", "2"))
PDF_DPI = int(os.getenv("PDF_DPI", "300"))
# ---- limits against hammering (documind/api/ratelimit.py). In memory: reset on restart, not shared between uvicorn workers.
# Sign-in: after LOGIN_MAX_FAILURES failures for one email within LOGIN_WINDOW_SECONDS, that email is locked until the window
# passes (HTTP 429); LOGIN_MAX_FAILURES_PER_IP failures from one address (any emails) lock that address the same way.
LOGIN_MAX_FAILURES = int(os.getenv("LOGIN_MAX_FAILURES", "5"))
LOGIN_MAX_FAILURES_PER_IP = int(os.getenv("LOGIN_MAX_FAILURES_PER_IP", "20"))
LOGIN_WINDOW_SECONDS = float(os.getenv("LOGIN_WINDOW_SECONDS", "900"))
# /extract + /extract/batch requests per address per minute (0 = no limit); a batch counts as one request.
EXTRACT_REQUESTS_PER_MINUTE = int(os.getenv("EXTRACT_REQUESTS_PER_MINUTE", "10"))
# Extraction requests allowed to WAIT for a free slot (on top of the MAX_CONCURRENT_EXTRACTIONS running); more -> HTTP 503.
MAX_QUEUED_EXTRACTIONS = int(os.getenv("MAX_QUEUED_EXTRACTIONS", "8"))
# Behind a reverse proxy only: take the client address from the last X-Forwarded-For entry instead of the connection.
TRUST_PROXY_HEADERS = os.getenv("TRUST_PROXY_HEADERS", "0").lower() in ("1", "true", "yes", "on")
# A sign-in token stops working this many days after it was issued (0 = never expires).
SESSION_TTL_DAYS = float(os.getenv("SESSION_TTL_DAYS", "30"))
