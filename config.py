from __future__ import annotations

import re
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "output"
LOGS_DIR = BASE_DIR / "logs"
PROVIDERS_DIR = BASE_DIR / "providers"
MUNICIPALITIES_JSON = BASE_DIR / "municipalities.json"
SCRAPER_LOG = LOGS_DIR / "scraper.log"
CONTACTS_CSV = OUTPUT_DIR / "municipal_contacts_bc.csv"
QUALITY_REPORT_CSV = BASE_DIR / "quality_report.csv"

LISTING_URL = "https://www.civicinfo.bc.ca/municipalities"
PAGE_TIMEOUT_MS = 30_000
REQUEST_RETRIES = 3
BACKOFF_SECONDS = [2, 4, 8]
EMAIL_PATTERN = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
