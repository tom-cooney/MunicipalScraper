from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path
from typing import Any

import pandas as pd

from config import CONTACTS_CSV, LOGS_DIR, LOGS_DIR, QUALITY_REPORT_CSV, SCRAPER_LOG, MUNICIPALITIES_JSON
from providers.civicinfo_bc import CivicInfoBCProvider, validate_email


def configure_logging() -> logging.Logger:
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("civicinfo.scraper")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()

    file_handler = logging.FileHandler(SCRAPER_LOG, encoding="utf-8")
    file_handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(logging.Formatter("%(levelname)s %(message)s"))

    logger.addHandler(file_handler)
    logger.addHandler(stream_handler)
    return logger


def save_outputs(records: list[dict[str, Any]], quality_issues: list[dict[str, Any]], logger: logging.Logger) -> None:
    CONTACTS_CSV.parent.mkdir(parents=True, exist_ok=True)
    output_columns = [
        "municipality_name",
        "province",
        "cao_name",
        "cao_title",
        "email",
        "source_url",
        "confidence_score",
        "scrape_date",
    ]
    if records:
        df = pd.DataFrame(records, columns=output_columns)
        df.to_csv(CONTACTS_CSV, index=False)
    else:
        pd.DataFrame(columns=output_columns).to_csv(CONTACTS_CSV, index=False)

    quality_columns = ["municipality_name", "issue_type", "details", "source_url"]
    if quality_issues:
        pd.DataFrame(quality_issues, columns=quality_columns).to_csv(QUALITY_REPORT_CSV, index=False)
    else:
        pd.DataFrame(columns=quality_columns).to_csv(QUALITY_REPORT_CSV, index=False)

    logger.info("Saved %s records and %s quality issues", len(records), len(quality_issues))


async def run_scraper() -> None:
    logger = configure_logging()
    logger.info("Scraper start")

    records: list[dict[str, Any]] = []
    quality_issues: list[dict[str, Any]] = []
    seen_keys: set[str] = set()

    async with CivicInfoBCProvider(headless=True) as provider:
        municipalities = await provider.get_municipalities()
        with open(MUNICIPALITIES_JSON, "w", encoding="utf-8") as handle:
            json.dump(municipalities, handle, indent=2)
        logger.info("Built municipality inventory: %s entries", len(municipalities))

        for index, municipality in enumerate(municipalities, start=1):
            logger.info("Processing municipality %s/%s: %s", index, len(municipalities), municipality["municipality_name"])
            record = await provider.get_contact_record(municipality)

            if not validate_email(record.get("email", "")):
                record["email"] = ""
                quality_issues.append({
                    "municipality_name": record["municipality_name"],
                    "issue_type": "missing_email",
                    "details": "Email is missing or malformed",
                    "source_url": record["source_url"],
                })
            if not record.get("cao_name") or not record.get("cao_title"):
                quality_issues.append({
                    "municipality_name": record["municipality_name"],
                    "issue_type": "missing_contact",
                    "details": "No CAO-equivalent contact extracted",
                    "source_url": record["source_url"],
                })
            if record.get("candidate_count", 0) > 1:
                quality_issues.append({
                    "municipality_name": record["municipality_name"],
                    "issue_type": "multiple_candidate_caos",
                    "details": f"{record['candidate_count']} candidate contacts found",
                    "source_url": record["source_url"],
                })
            if record.get("confidence_score", 0) < 75:
                quality_issues.append({
                    "municipality_name": record["municipality_name"],
                    "issue_type": "low_confidence_match",
                    "details": f"Confidence score {record['confidence_score']}",
                    "source_url": record["source_url"],
                })

            dedupe_key = f"{record['municipality_name'].strip().lower()}::{record.get('email', '').strip().lower()}"
            if dedupe_key in seen_keys:
                quality_issues.append({
                    "municipality_name": record["municipality_name"],
                    "issue_type": "duplicate_record",
                    "details": "Duplicate municipality/email combination",
                    "source_url": record["source_url"],
                })
                continue
            seen_keys.add(dedupe_key)
            records.append({key: value for key, value in record.items() if key != "candidate_count"})

            if len(records) % 25 == 0:
                logger.info("Saving incremental results after %s municipalities", len(records))
                save_outputs(records, quality_issues, logger)

    save_outputs(records, quality_issues, logger)
    logger.info("Scraper completion summary: %s records processed", len(records))


def main() -> None:
    asyncio.run(run_scraper())


if __name__ == "__main__":
    main()
