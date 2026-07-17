from __future__ import annotations

import asyncio
import logging
import re
from datetime import datetime, timezone
from typing import Any, Optional

from playwright.async_api import Page, async_playwright

from config import BACKOFF_SECONDS, EMAIL_PATTERN, LISTING_URL, PAGE_TIMEOUT_MS, REQUEST_RETRIES
from providers.base_provider import BaseProvider


class CivicInfoBCProvider(BaseProvider):
    """Scrape municipal staff contact information from CivicInfo BC."""

    def __init__(self, headless: bool = True) -> None:
        self.base_url = "https://www.civicinfo.bc.ca"
        self.headless = headless
        self.logger = logging.getLogger("civicinfo.provider")
        self.playwright = None
        self.browser = None
        self.context = None
        self.page: Optional[Page] = None

    async def __aenter__(self) -> "CivicInfoBCProvider":
        self.playwright = await async_playwright().start()
        launch_args = ["--disable-blink-features=AutomationControlled"]
        self.browser = await self.playwright.chromium.launch(headless=self.headless, args=launch_args)
        self.context = await self.browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            viewport={"width": 1440, "height": 900},
            ignore_https_errors=True,
        )
        self.page = await self.context.new_page()
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        for resource in (self.page, self.context, self.browser):
            if resource is None:
                continue
            try:
                if hasattr(resource, "close"):
                    await resource.close()
            except Exception:
                pass
        if self.playwright is not None:
            try:
                await self.playwright.stop()
            except Exception:
                pass

    async def get_municipalities(self) -> list[dict[str, str]]:
        """Build an inventory of municipalities from the listing pages."""
        if self.page is None:
            raise RuntimeError("Provider context has not been initialized")

        municipalities: list[dict[str, str]] = []
        page_number = 1
        while page_number <= 20:
            url = LISTING_URL if page_number == 1 else f"{LISTING_URL}?pn={page_number}"
            self.logger.info("Scraping municipality listing page %s", page_number)
            try:
                await self._goto(url)
            except Exception as exc:  # pragma: no cover - defensive path
                self.logger.exception("Failed to navigate to %s: %s", url, exc)
                break

            items = await self._extract_listing_items()
            if not items:
                break

            municipalities.extend(items)
            if len(items) < 25:
                break
            page_number += 1

        self.logger.info("Collected %s municipalities", len(municipalities))
        return municipalities

    async def get_contact_record(self, municipality: dict[str, str]) -> dict[str, Any]:
        """Extract the most likely CAO-equivalent contact for a municipality."""
        if self.page is None:
            raise RuntimeError("Provider context has not been initialized")

        profile_url = municipality.get("profile_url", "")
        municipality_name = municipality.get("municipality_name", "")
        self.logger.info("Processing municipality %s", municipality_name)

        try:
            await self._goto(profile_url)
        except Exception as exc:  # pragma: no cover - defensive path
            self.logger.exception("Failed to load profile for %s: %s", municipality_name, exc)
            return self._build_empty_record(municipality_name, profile_url, 25)

        page_text = await self.page.evaluate("() => document.body.innerText")
        mailto_emails = await self._extract_mailto_emails()
        page_emails = [email for email in re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", page_text) if validate_email(email)]
        emails = mailto_emails + page_emails
        email_values = list(dict.fromkeys(emails))

        candidate_contacts = await self._extract_staff_candidates()
        if not candidate_contacts:
            selected_contact = None
            email = email_values[0] if email_values else ""
            confidence = 25 if email else 25
            return self._build_empty_record(municipality_name, profile_url, confidence, email=email)

        selected_contact = None
        for candidate in candidate_contacts:
            role = classify_contact_role(candidate["title"])
            if role is None:
                continue
            if selected_contact is None or role["rank"] < selected_contact["role_rank"]:
                selected_contact = {
                    **candidate,
                    "role_rank": role["rank"],
                    "role_score": role["score"],
                    "role_label": role["label"],
                }

        if selected_contact is None:
            return {
                **self._build_empty_record(municipality_name, profile_url, 25),
                "candidate_count": len(candidate_contacts),
            }

        email = self._select_email(selected_contact, email_values)
        confidence = self._score_confidence(selected_contact["role_score"], bool(email), email in email_values)
        return {
            "municipality_name": municipality_name,
            "province": "BC",
            "cao_name": selected_contact["name"],
            "cao_title": selected_contact["title"],
            "email": email,
            "source_url": profile_url,
            "confidence_score": confidence,
            "scrape_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            "candidate_count": len(candidate_contacts),
        }

    async def _goto(self, url: str) -> None:
        if self.page is None:
            raise RuntimeError("Page is not initialized")

        for attempt in range(REQUEST_RETRIES):
            try:
                await self.page.goto(url, wait_until="domcontentloaded", timeout=PAGE_TIMEOUT_MS)
                await self.page.wait_for_timeout(1000)
                return
            except Exception as exc:
                if attempt == REQUEST_RETRIES - 1:
                    raise exc
                await asyncio.sleep(BACKOFF_SECONDS[attempt])

    async def _extract_listing_items(self) -> list[dict[str, str]]:
        if self.page is None:
            return []

        raw_items = await self.page.locator("li").evaluate_all(
            """
            (elements) => elements.map((el) => {
                const anchors = Array.from(el.querySelectorAll('a'));
                return {
                    hrefs: anchors.map((a) => a.getAttribute('href') || '').filter(Boolean),
                    texts: anchors.map((a) => (a.textContent || '').trim()).filter(Boolean),
                    text: (el.textContent || '').trim()
                };
            })
            """
        )

        municipalities: list[dict[str, str]] = []
        seen: set[str] = set()
        for item in raw_items:
            profile_href = next((href for href in item.get("hrefs", []) if "municipalities?id=" in href), None)
            if not profile_href:
                continue
            profile_url = self._normalize_url(profile_href)
            if profile_url in seen:
                continue
            seen.add(profile_url)
            anchor_texts = [text for text in item.get("texts", []) if text]
            municipality_name = anchor_texts[0].strip() if anchor_texts else item.get("text", "").splitlines()[0].strip()
            municipalities.append({
                "municipality_name": municipality_name,
                "profile_url": profile_url,
            })
        return municipalities

    async def _extract_mailto_emails(self) -> list[str]:
        if self.page is None:
            return []

        hrefs = await self.page.locator("a[href^='mailto:']").evaluate_all(
            """
            (elements) => elements.map((el) => el.getAttribute('href') || '').filter(Boolean)
            """
        )
        return [href.replace("mailto:", "").strip() for href in hrefs if validate_email(href.replace("mailto:", "").strip())]

    async def _extract_staff_candidates(self) -> list[dict[str, str]]:
        if self.page is None:
            return []

        staff_section = self.page.locator("li").filter(has_text="Staff")
        if await staff_section.count() == 0:
            return []

        rows = await staff_section.locator("table tr").evaluate_all(
            """
            (elements) => elements.map((element) => Array.from(element.querySelectorAll('th, td')).map((cell) => (cell.textContent || '').trim()))
            """
        )

        candidates: list[dict[str, str]] = []
        for row in rows:
            if len(row) < 2:
                continue
            name_cell = row[0]
            title_cell = row[1]
            if not name_cell or not title_cell:
                continue
            if "name" in name_cell.lower() or "position" in title_cell.lower():
                continue
            if "please note" in title_cell.lower() or "municipalities and regional districts" in title_cell.lower():
                continue
            cleaned_name = re.sub(r"[\*†‡§¶¿,]", "", name_cell).strip()
            cleaned_name = re.sub(r"\s+", " ", cleaned_name).strip(" ,")
            if not cleaned_name:
                continue
            candidates.append({
                "name": cleaned_name,
                "title": title_cell.strip(),
            })
        return candidates

    def _build_empty_record(self, municipality_name: str, profile_url: str, confidence: int, email: str = "") -> dict[str, Any]:
        return {
            "municipality_name": municipality_name,
            "province": "BC",
            "cao_name": "",
            "cao_title": "",
            "email": email,
            "source_url": profile_url,
            "confidence_score": confidence,
            "scrape_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        }

    def _select_email(self, selected_contact: dict[str, Any], email_values: list[str]) -> str:
        mailto_email = selected_contact.get("email")
        if mailto_email:
            return mailto_email
        if email_values:
            return email_values[0]
        return ""

    def _score_confidence(self, role_score: int, has_email: bool, email_is_generic: bool) -> int:
        if role_score >= 100:
            base_score = 100
        elif role_score >= 90:
            base_score = 90
        elif role_score >= 75:
            base_score = 75
        elif role_score >= 50:
            base_score = 50
        else:
            base_score = 25
        if not has_email:
            return max(25, base_score - 25)
        if email_is_generic:
            return max(50, base_score - 25)
        return base_score

    def _normalize_url(self, href: str) -> str:
        if href.startswith("http://") or href.startswith("https://"):
            return href
        if href.startswith("/"):
            return f"{self.base_url}{href}"
        return f"{self.base_url}/{href}"


def validate_email(email: str) -> bool:
    """Return True when an email is structurally valid."""
    if not email:
        return False
    return bool(EMAIL_PATTERN.match(email.strip()))


def classify_contact_role(title: str) -> Optional[dict[str, Any]]:
    """Classify a contact title using the required CAO-equivalent priority rules."""
    normalized_title = " ".join(title.lower().split()) if title else ""
    if not normalized_title:
        return None

    ignored_phrases = [
        "mayor",
        "deputy mayor",
        "councillor",
        "alderman",
        "reeve",
        "trustee",
    ]
    if any(phrase in normalized_title for phrase in ignored_phrases):
        return None

    priority_rules = [
        (1, 100, ("chief administrative officer",)),
        (2, 90, ("cao", "municipal administrator", "village administrator", "town administrator")),
        (3, 90, ("city manager",)),
        (4, 90, ("senior administrative officer", "sao")),
        (5, 75, ("administrator",)),
        (6, 75, ("manager", "chief executive officer", "ceo", "executive officer")),
    ]

    for rank, score, keywords in priority_rules:
        if any(keyword in normalized_title for keyword in keywords):
            return {"rank": rank, "score": score, "label": title.strip()}

    return None
