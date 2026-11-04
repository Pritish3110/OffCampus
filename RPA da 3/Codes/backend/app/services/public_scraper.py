from __future__ import annotations

import json
import logging
import random
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html import unescape
from typing import Callable
from urllib.parse import urljoin, urlparse, urlunparse

import requests

from ..config import settings

logger = logging.getLogger(__name__)

BROWSER_USER_AGENTS = [
    (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 "
        "(KHTML, like Gecko) Version/17.4 Safari/605.1.15"
    ),
    (
        "Mozilla/5.0 (X11; Linux x86_64; rv:124.0) Gecko/20100101 Firefox/124.0"
    ),
]
DEFAULT_HEADERS = {
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,application/json;q=0.8,*/*;q=0.7",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.google.com/",
    "Connection": "keep-alive",
}
RELATIVE_POSTED_PATTERN = re.compile(
    r"(?P<value>\d+)\s*(?P<unit>minute|hour|day|week|month)s?\s+ago",
    re.IGNORECASE,
)
WORD_PATTERN = re.compile(r"\s+")
QUERY_TOKEN_PATTERN = re.compile(r"[a-zA-Z][a-zA-Z0-9+#.\-]{1,}")
REQUEST_TIMEOUT_SECONDS = 18
REQUEST_RETRIES = 3
MODE_PRIORITY = {"strict": 0, "no_location": 1, "broad": 2}
REQUEST_DELAY_RANGE_SECONDS = (1.0, 3.0)
BLOCKED_STATUS_CODES = {403, 429}
_REQUEST_STATE = threading.local()
_DISABLED_SOURCES: set[str] = set()
_DISABLED_SOURCES_LOCK = threading.Lock()


def _request_failure_buffer() -> list[dict]:
    if not hasattr(_REQUEST_STATE, "failures"):
        _REQUEST_STATE.failures = []
    return _REQUEST_STATE.failures


def _clear_request_failures() -> None:
    _request_failure_buffer().clear()


def _consume_request_failures() -> list[dict]:
    failures = list(_request_failure_buffer())
    _clear_request_failures()
    return failures


def _record_request_failure(url: str, reason: str, attempt: int | None = None) -> None:
    payload = {"url": url, "reason": reason}
    if attempt is not None:
        payload["attempt"] = attempt
    _request_failure_buffer().append(payload)


def _get_request_session() -> requests.Session:
    session = getattr(_REQUEST_STATE, "session", None)
    if session is None:
        session = requests.Session()
        _REQUEST_STATE.session = session
    return session


def _build_browser_headers(url: str) -> dict[str, str]:
    _ = url
    return {
        **DEFAULT_HEADERS,
        "User-Agent": random.choice(BROWSER_USER_AGENTS),
    }


def _utc_now() -> datetime:
    return datetime.utcnow().replace(tzinfo=timezone.utc)


def _normalize_whitespace(value: str) -> str:
    return WORD_PATTERN.sub(" ", unescape(value or "")).strip()


def _strip_tags(value: str) -> str:
    return _normalize_whitespace(re.sub(r"<[^>]+>", " ", value or ""))


def _build_soup(html_text: str):
    try:
        from bs4 import BeautifulSoup  # type: ignore
    except ImportError:
        return None
    return BeautifulSoup(html_text or "", "html.parser")


def _select_text(node, selectors: list[str]) -> str:
    if node is None:
        return ""

    for selector in selectors:
        try:
            candidate = node.select_one(selector)
        except Exception:  # noqa: BLE001
            candidate = None
        if candidate is None:
            continue
        text = _normalize_whitespace(candidate.get_text(" ", strip=True))
        if text:
            return text
    return ""


def _select_attr(node, selectors: list[str], attribute: str) -> str:
    if node is None:
        return ""

    for selector in selectors:
        try:
            candidate = node.select_one(selector)
        except Exception:  # noqa: BLE001
            candidate = None
        if candidate is None:
            continue
        value = _normalize_whitespace(candidate.get(attribute) or "")
        if value:
            return value
    return ""


def normalize_job_link(link: str, base_url: str | None = None) -> str:
    absolute_link = urljoin(base_url or "", (link or "").strip())
    if not absolute_link:
        return ""

    parsed = urlparse(absolute_link)
    cleaned = parsed._replace(query="", fragment="")
    normalized = urlunparse(cleaned)
    return normalized.rstrip("/").lower()


def _query_tokens(query: str) -> list[str]:
    return [token.lower() for token in QUERY_TOKEN_PATTERN.findall(query or "") if len(token) > 2]


def _fit(item: dict, query: str, location: str) -> bool:
    text = " ".join(
        [
            item.get("title", ""),
            item.get("company", ""),
            item.get("location", ""),
            item.get("keywords", ""),
        ]
    ).lower()

    if query and query.lower() not in text:
        return True

    if location and location.lower() not in text and "remote" not in text:
        return True

    return True


def _rate_limit_pause() -> None:
    time.sleep(random.uniform(*REQUEST_DELAY_RANGE_SECONDS))


def detect_platform(link: str) -> str:
    value = (link or "").lower()
    mapping = {
        "linkedin.com/jobs/view": "LinkedIn",
        "wellfound.com": "Wellfound",
        "greenhouse.io": "Greenhouse",
        "lever.co": "Lever",
        "workday.com": "Workday",
        "taleo.net": "Taleo",
        "icims.com": "iCIMS",
        "indeed.com": "Indeed",
        "glassdoor.com": "Glassdoor",
        "smartrecruiters.com": "SmartRecruiters",
    }
    for needle, platform in mapping.items():
        if needle in value:
            return platform
    return "Other"


def feasibility_for_link(link: str) -> str:
    value = (link or "").lower()
    if "linkedin.com/jobs/view" in value:
        return "manual"
    if any(token in value for token in ["wellfound", "greenhouse", "lever", "smartrecruiters"]):
        return "manual"
    if any(token in value for token in ["workday", "taleo", "icims"]):
        return "manual"
    return "manual"


def humanize_posted_label(posted_at: datetime | None) -> str:
    if posted_at is None:
        return "Unknown"

    delta = _utc_now() - posted_at.replace(tzinfo=timezone.utc)
    minutes = max(int(delta.total_seconds() // 60), 0)
    if minutes < 60:
        return f"{minutes or 1} min ago"

    hours = minutes // 60
    if hours < 24:
        return f"{hours} hour{'s' if hours != 1 else ''} ago"

    days = hours // 24
    return f"{days} day{'s' if days != 1 else ''} ago"


def parse_posted_datetime(raw_value) -> datetime | None:
    if raw_value in (None, ""):
        return None

    if isinstance(raw_value, datetime):
        if raw_value.tzinfo is None:
            return raw_value.replace(tzinfo=timezone.utc)
        return raw_value.astimezone(timezone.utc)

    if isinstance(raw_value, (int, float)):
        timestamp = float(raw_value)
        if timestamp > 10_000_000_000:
            timestamp = timestamp / 1000
        return datetime.fromtimestamp(timestamp, tz=timezone.utc)

    value = _normalize_whitespace(str(raw_value))
    if not value:
        return None

    lower_value = value.lower()
    if lower_value in {"just now", "moments ago", "today", "new"}:
        return _utc_now()
    if lower_value == "yesterday":
        return _utc_now() - timedelta(days=1)

    relative_match = RELATIVE_POSTED_PATTERN.search(lower_value)
    if relative_match:
        magnitude = int(relative_match.group("value"))
        unit = relative_match.group("unit").lower()
        unit_map = {
            "minute": timedelta(minutes=magnitude),
            "hour": timedelta(hours=magnitude),
            "day": timedelta(days=magnitude),
            "week": timedelta(weeks=magnitude),
            "month": timedelta(days=30 * magnitude),
        }
        return _utc_now() - unit_map[unit]

    try:
        iso_value = value.replace("Z", "+00:00")
        parsed = datetime.fromisoformat(iso_value)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    except ValueError:
        pass

    try:
        parsed = parsedate_to_datetime(value)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    except (TypeError, ValueError):
        return None


def _is_recent(posted_at: datetime | None) -> bool:
    if posted_at is None:
        return False
    age = _utc_now() - posted_at.replace(tzinfo=timezone.utc)
    return age <= timedelta(days=settings.job_recency_days)


def _normalize_job(
    *,
    title: str,
    company: str,
    location: str,
    link: str,
    source: str,
    platform: str,
    posted_raw,
    category: str = "Manual Apply",
    apply_mode: str | None = None,
    manual_reason: str | None = None,
) -> dict | None:
    normalized_link = normalize_job_link(link)
    if not title or not company or not normalized_link:
        return None

    posted_at = parse_posted_datetime(posted_raw)
    if not _is_recent(posted_at):
        return None

    inferred_platform = platform or detect_platform(normalized_link)
    inferred_apply_mode = apply_mode or feasibility_for_link(normalized_link)
    inferred_category = category
    if inferred_apply_mode == "easy_apply":
        inferred_category = "Easy Apply"
    elif inferred_category not in {"Easy Apply", "Manual Apply"}:
        inferred_category = "Manual Apply"

    return {
        "title": _normalize_whitespace(title),
        "company": _normalize_whitespace(company),
        "location": _normalize_whitespace(location) or "Remote",
        "link": normalized_link,
        "source": source,
        "platform": inferred_platform,
        "posted_at": posted_at,
        "posted_ts": int(posted_at.timestamp()) if posted_at else None,
        "posted_label": humanize_posted_label(posted_at),
        "category": inferred_category,
        "status": "Not Applied",
        "apply_mode": inferred_apply_mode,
        "feasibility": inferred_apply_mode,
        "manual_reason": manual_reason if inferred_apply_mode != "easy_apply" else None,
    }


def safe_request(url: str, params: dict | None = None, retries: int = REQUEST_RETRIES) -> requests.Response | None:
    session = _get_request_session()
    last_reason = "Unknown request failure."

    for attempt in range(1, retries + 1):
        headers = _build_browser_headers(url)
        try:
            _rate_limit_pause()
            response = session.get(
                url,
                headers=headers,
                params=params,
                timeout=REQUEST_TIMEOUT_SECONDS,
                allow_redirects=True,
            )
        except requests.Timeout as error:
            last_reason = f"Timeout: {error}"
            logger.warning("Timeout for %s on attempt %s/%s: %s", url, attempt, retries, error)
            if attempt == retries:
                _record_request_failure(url, last_reason, attempt)
            continue
        except requests.RequestException as error:
            last_reason = str(error)
            logger.warning("Request error for %s on attempt %s/%s: %s", url, attempt, retries, error)
            if attempt == retries:
                _record_request_failure(url, last_reason, attempt)
            continue

        if response.status_code in BLOCKED_STATUS_CODES:
            last_reason = f"HTTP {response.status_code} blocked request"
            logger.warning("Blocked response for %s on attempt %s/%s: %s", url, attempt, retries, response.status_code)
            if attempt == retries:
                _record_request_failure(url, last_reason, attempt)
            continue

        if response.ok:
            return response

        last_reason = f"HTTP {response.status_code}"
        logger.warning("Unexpected response for %s on attempt %s/%s: %s", url, attempt, retries, response.status_code)
        if attempt == retries:
            _record_request_failure(url, last_reason, attempt)

    logger.warning("Skipping %s after %s attempts: %s", url, retries, last_reason)
    return None


def _request_text(url: str, params: dict | None = None) -> str:
    response = safe_request(url, params=params)
    return response.text if response is not None else ""


def _request_json(url: str, params: dict | None = None) -> dict | list:
    response = safe_request(url, params=params)
    if response is None:
        return {}
    try:
        return response.json()
    except ValueError as error:
        reason = f"Invalid JSON response: {error}"
        logger.warning("JSON decode failed for %s: %s", url, error)
        _record_request_failure(url, reason)
        return {}


def _classify_linkedin_listing(link: str) -> tuple[str, str, str | None]:
    _ = feasibility_for_link(link)
    return "Manual Apply", "manual", "LinkedIn listings are verified for Easy Apply only after DOM inspection."


def _extract_linked_html_jobs(html_text: str) -> list[dict]:
    soup = _build_soup(html_text)
    blocks = re.findall(
        r"<li[^>]*>(.*?)</li>",
        html_text,
        flags=re.IGNORECASE | re.DOTALL,
    )
    jobs = []
    seen_links = set()

    if soup is not None:
        for card in soup.select("li"):
            anchor = card.select_one("a.base-card__full-link, a[href*='/jobs/view/']")
            if anchor is None:
                continue

            link = normalize_job_link(anchor.get("href") or "", "https://www.linkedin.com")
            if not link or link in seen_links:
                continue

            title = _select_text(
                card,
                [
                    "h3.base-search-card__title",
                    "h3",
                ],
            ) or _normalize_whitespace(anchor.get_text(" ", strip=True))
            company = _select_text(
                card,
                [
                    "h4.base-search-card__subtitle",
                    "a.hidden-nested-link",
                    "h4",
                ],
            )
            location = _select_text(card, ["span.job-search-card__location", ".job-search-card__location"])
            time_node = card.select_one("time")
            posted_raw = ""
            if time_node is not None:
                posted_raw = time_node.get("datetime") or _normalize_whitespace(time_node.get_text(" ", strip=True))

            normalized = _normalize_job(
                title=title,
                company=company,
                location=location or "Remote",
                link=link,
                source="LinkedIn Guest",
                platform="LinkedIn",
                posted_raw=posted_raw or None,
            )
            if normalized:
                jobs.append(normalized)
                seen_links.add(normalized["link"])

        if jobs:
            return jobs

    for block in blocks:
        link_match = re.search(r'href="(?P<link>[^"]+/jobs/view/[^"]+)"', block, flags=re.IGNORECASE)
        title_match = re.search(
            r'class="[^"]*base-search-card__title[^"]*"[^>]*>(?P<title>.*?)</',
            block,
            flags=re.IGNORECASE | re.DOTALL,
        )
        company_match = re.search(
            r'class="[^"]*base-search-card__subtitle[^"]*"[^>]*>(?P<company>.*?)</',
            block,
            flags=re.IGNORECASE | re.DOTALL,
        )
        location_match = re.search(
            r'class="[^"]*job-search-card__location[^"]*"[^>]*>(?P<location>.*?)</',
            block,
            flags=re.IGNORECASE | re.DOTALL,
        )
        posted_match = re.search(r"<time[^>]*datetime=\"(?P<datetime>[^\"]+)\"", block, flags=re.IGNORECASE)

        normalized = _normalize_job(
            title=_strip_tags(title_match.group("title")) if title_match else "",
            company=_strip_tags(company_match.group("company")) if company_match else "",
            location=_strip_tags(location_match.group("location")) if location_match else "Remote",
            link=normalize_job_link(link_match.group("link"), "https://www.linkedin.com") if link_match else "",
            source="LinkedIn Guest",
            platform="LinkedIn",
            posted_raw=posted_match.group("datetime") if posted_match else None,
        )
        if normalized and normalized["link"] not in seen_links:
            jobs.append(normalized)
            seen_links.add(normalized["link"])

    return jobs


def scrape_linkedin_jobs(query: str, location: str) -> list[dict]:
    jobs = []
    for start in (0, 25, 50):
        params = {"keywords": query, "start": start}
        if location:
            params["location"] = location

        html_text = _request_text(
            "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search",
            params=params,
        )
        if not html_text:
            logger.warning("LinkedIn Guest request returned no content for query='%s' location='%s' start=%s.", query, location, start)
            break
        page_items = _extract_linked_html_jobs(html_text)
        if not page_items:
            break

        for item in page_items:
            category, apply_mode, manual_reason = _classify_linkedin_listing(item["link"])
            jobs.append(
                {
                    **item,
                    "category": category,
                    "apply_mode": apply_mode,
                    "feasibility": apply_mode,
                    "manual_reason": manual_reason,
                }
            )
    return jobs


def scrape_weworkremotely_jobs(query: str, location: str) -> list[dict]:
    _ = location
    xml_text = _request_text("https://weworkremotely.com/categories/remote-programming-jobs.rss")
    if not xml_text:
        logger.warning("WeWorkRemotely RSS request returned no content.")
        return []
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as error:
        logger.warning("WeWorkRemotely RSS parse failed: %s", error)
        _record_request_failure("https://weworkremotely.com/categories/remote-programming-jobs.rss", f"RSS parse failed: {error}")
        return []
    jobs = []

    for item in root.findall(".//item"):
        title = item.findtext("title", default="")
        link = item.findtext("link", default="")
        pub_date = item.findtext("pubDate", default="")
        description = _strip_tags(item.findtext("description", default=""))
        segments = [segment.strip() for segment in title.split(":")]
        company = segments[0] if len(segments) > 1 else "WeWorkRemotely Company"
        role = segments[-1] if segments else title

        normalized = _normalize_job(
            title=role,
            company=company,
            location="Remote",
            link=link,
            source="WeWorkRemotely RSS",
            platform="WeWorkRemotely",
            posted_raw=pub_date,
        )
        if normalized and _fit(normalized | {"keywords": description}, query, location):
            jobs.append(normalized)

    return jobs


def scrape_remoteok_jobs(query: str, location: str) -> list[dict]:
    _ = location
    html_text = _request_text("https://remoteok.com/remote-dev-jobs")
    if not html_text:
        logger.warning("RemoteOK request returned no content.")
        return []
    jobs = []
    soup = _build_soup(html_text)

    if soup is not None:
        for row in soup.select("tr.job"):
            anchor = row.select_one("a[itemprop='url'], a[href*='/remote-jobs/']")
            href = (row.get("data-href") or (anchor.get("href") if anchor else "") or "").strip()
            title = _select_text(row, ["h2[itemprop='title']", "h2", "[itemprop='title']"])
            company = _select_text(row, ["h3[itemprop='name']", "h3", "[itemprop='name']"])
            location_text = _select_text(row, [".location", ".tags .location"]) or "Remote"
            time_node = row.select_one("time")
            posted_raw = ""
            if time_node is not None:
                posted_raw = time_node.get("datetime") or _normalize_whitespace(time_node.get_text(" ", strip=True))

            normalized = _normalize_job(
                title=title,
                company=company,
                location=location_text,
                link=urljoin("https://remoteok.com", href),
                source="RemoteOK HTML",
                platform="RemoteOK",
                posted_raw=posted_raw or None,
            )
            if normalized and _fit(normalized, query, location):
                jobs.append(normalized)

        if jobs:
            return jobs

    rows = re.findall(r"<tr[^>]*class=\"[^\"]*job[^\"]*\"[^>]*>(.*?)</tr>", html_text, flags=re.IGNORECASE | re.DOTALL)

    for row in rows:
        title_match = re.search(r'itemprop="title"[^>]*>(?P<title>.*?)</h2>', row, flags=re.IGNORECASE | re.DOTALL)
        company_match = re.search(r'itemprop="name"[^>]*>(?P<company>.*?)</h3>', row, flags=re.IGNORECASE | re.DOTALL)
        link_match = re.search(r'href="(?P<link>/remote-jobs/[^\"]+)"', row, flags=re.IGNORECASE)
        location_match = re.search(r'class="location"[^>]*>(?P<location>.*?)</div>', row, flags=re.IGNORECASE | re.DOTALL)
        posted_match = re.search(r'datetime="(?P<datetime>[^\"]+)"', row, flags=re.IGNORECASE)
        title = _strip_tags(title_match.group("title")) if title_match else ""
        company = _strip_tags(company_match.group("company")) if company_match else ""

        normalized = _normalize_job(
            title=title,
            company=company,
            location=_strip_tags(location_match.group("location")) if location_match else "Remote",
            link=urljoin("https://remoteok.com", link_match.group("link")) if link_match else "",
            source="RemoteOK HTML",
            platform="RemoteOK",
            posted_raw=posted_match.group("datetime") if posted_match else None,
        )
        if normalized and _fit(normalized, query, location):
            jobs.append(normalized)

    return jobs


def scrape_arbeitnow_jobs(query: str, location: str) -> list[dict]:
    payload = _request_json("https://www.arbeitnow.com/api/job-board-api")
    if not payload:
        logger.warning("Arbeitnow API request returned no payload.")
        return []
    jobs = []
    items = payload.get("data", []) if isinstance(payload, dict) else []

    for item in items:
        title = item.get("title", "")
        company = item.get("company_name", "")
        location_text = item.get("location", "") or "Remote"
        normalized = _normalize_job(
            title=title,
            company=company,
            location=location_text,
            link=item.get("url", ""),
            source="Arbeitnow API",
            platform="Arbeitnow",
            posted_raw=item.get("created_at"),
            category="Manual Apply",
            apply_mode="simple_form",
            manual_reason="Public external application flow requires manual review.",
        )
        if normalized and _fit(normalized, query, location):
            jobs.append(normalized)

    return jobs


def scrape_indeed_jobs(query: str, location: str) -> list[dict]:
    html_text = _request_text(
        "https://www.indeed.com/jobs",
        params={"q": query, "l": location or None},
    )
    if not html_text:
        logger.warning("Indeed request returned no content for query='%s' location='%s'.", query, location)
        return []
    jobs = []
    soup = _build_soup(html_text)

    if soup is not None:
        for card in soup.select("div.job_seen_beacon, div.slider_container, div.cardOutline"):
            anchor = card.select_one("a.jcs-JobTitle, h2 a, a[data-jk], a[href*='/viewjob']")
            if anchor is None:
                continue

            title = _normalize_whitespace(anchor.get("title") or anchor.get_text(" ", strip=True))
            company = _select_text(
                card,
                [
                    '[data-testid="company-name"]',
                    ".companyName",
                ],
            )
            location_text = _select_text(
                card,
                [
                    '[data-testid="text-location"]',
                    '[data-testid="job-location"]',
                    ".companyLocation",
                ],
            ) or (location or "Remote")
            posted_raw = _select_text(card, ['[data-testid="myJobsStateDate"]', ".date"])
            normalized = _normalize_job(
                title=title,
                company=company,
                location=location_text,
                link=urljoin("https://www.indeed.com", anchor.get("href") or ""),
                source="Indeed Public",
                platform="Indeed",
                posted_raw=posted_raw or None,
                category="Manual Apply",
                apply_mode="simple_form",
                manual_reason="Indeed redirects to an external or login-protected application flow.",
            )
            if normalized and _fit(normalized, query, location):
                jobs.append(normalized)

        if jobs:
            return jobs

    cards = re.findall(r"<div[^>]*class=\"[^\"]*job_seen_beacon[^\"]*\"[^>]*>(.*?)</div>\s*</div>", html_text, flags=re.IGNORECASE | re.DOTALL)

    for card in cards:
        title_match = re.search(r'title="(?P<title>[^"]+)"', card, flags=re.IGNORECASE)
        company_match = re.search(r'data-testid="company-name"[^>]*>(?P<company>.*?)</span>', card, flags=re.IGNORECASE | re.DOTALL)
        link_match = re.search(r'href="(?P<link>/rc/clk\?[^"]+|/pagead/clk\?[^"]+|/viewjob\?[^"]+)"', card, flags=re.IGNORECASE)
        location_match = re.search(r'data-testid="job-location"[^>]*>(?P<location>.*?)</div>', card, flags=re.IGNORECASE | re.DOTALL)
        posted_match = re.search(r'data-testid="myJobsStateDate"[^>]*>(?P<posted>.*?)</span>', card, flags=re.IGNORECASE | re.DOTALL)

        title = title_match.group("title") if title_match else ""
        company = _strip_tags(company_match.group("company")) if company_match else ""
        location_text = _strip_tags(location_match.group("location")) if location_match else (location or "Remote")
        normalized = _normalize_job(
            title=title,
            company=company,
            location=location_text,
            link=urljoin("https://www.indeed.com", link_match.group("link")) if link_match else "",
            source="Indeed Public",
            platform="Indeed",
            posted_raw=_strip_tags(posted_match.group("posted")) if posted_match else None,
            category="Manual Apply",
            apply_mode="simple_form",
            manual_reason="Indeed redirects to an external or login-protected application flow.",
        )
        if normalized and _fit(normalized, query, location):
            jobs.append(normalized)

    return jobs


def scrape_glassdoor_jobs(query: str, location: str) -> list[dict]:
    html_text = _request_text(
        "https://www.glassdoor.com/Job/jobs.htm",
        params={"sc.keyword": query, "locT": "C", "locId": "1", "suggestCount": "0"},
    )
    if not html_text:
        logger.warning("Glassdoor request returned no content for query='%s'.", query)
        return []
    jobs = []
    soup = _build_soup(html_text)

    if soup is not None:
        for card in soup.select("li.react-job-listing, article[data-test='jobListing']"):
            anchor = card.select_one("a[data-test='job-link'], a[href*='jobListing.htm'], a[href*='/job-listing/']")
            if anchor is None:
                continue

            title = _normalize_whitespace(anchor.get_text(" ", strip=True))
            company = _select_text(card, ["[data-test='employer-name']"])
            location_text = _select_text(card, ["[data-test='emp-location']"]) or "Remote"
            posted_raw = _select_text(card, ["[data-test='job-age']"])
            normalized = _normalize_job(
                title=title,
                company=company,
                location=location_text,
                link=urljoin("https://www.glassdoor.com", anchor.get("href") or ""),
                source="Glassdoor Public",
                platform="Glassdoor",
                posted_raw=posted_raw or None,
                category="Manual Apply",
                apply_mode="manual",
                manual_reason="Glassdoor applications usually require manual continuation.",
            )
            if normalized and _fit(normalized, query, location):
                jobs.append(normalized)

        if jobs:
            return jobs

    cards = re.findall(
        r"<li[^>]*class=\"[^\"]*react-job-listing[^\"]*\"[^>]*>(.*?)</li>",
        html_text,
        flags=re.IGNORECASE | re.DOTALL,
    )

    for card in cards:
        title_match = re.search(r'data-test="job-link"[^>]*>(?P<title>.*?)</a>', card, flags=re.IGNORECASE | re.DOTALL)
        company_match = re.search(r'data-test="employer-name"[^>]*>(?P<company>.*?)</div>', card, flags=re.IGNORECASE | re.DOTALL)
        link_match = re.search(r'href="(?P<link>/partner/jobListing\.htm\?[^"]+)"', card, flags=re.IGNORECASE)
        location_match = re.search(r'data-test="emp-location"[^>]*>(?P<location>.*?)</div>', card, flags=re.IGNORECASE | re.DOTALL)
        posted_match = re.search(r'data-test="job-age"[^>]*>(?P<posted>.*?)</div>', card, flags=re.IGNORECASE | re.DOTALL)

        title = _strip_tags(title_match.group("title")) if title_match else ""
        company = _strip_tags(company_match.group("company")) if company_match else ""
        location_text = _strip_tags(location_match.group("location")) if location_match else "Remote"
        normalized = _normalize_job(
            title=title,
            company=company,
            location=location_text,
            link=urljoin("https://www.glassdoor.com", link_match.group("link")) if link_match else "",
            source="Glassdoor Public",
            platform="Glassdoor",
            posted_raw=_strip_tags(posted_match.group("posted")) if posted_match else None,
            category="Manual Apply",
            apply_mode="manual",
            manual_reason="Glassdoor applications usually require manual continuation.",
        )
        if normalized and _fit(normalized, query, location):
            jobs.append(normalized)

    return jobs


def _iter_json_objects(payload):
    if isinstance(payload, list):
        for item in payload:
            yield from _iter_json_objects(item)
        return

    if isinstance(payload, dict):
        yield payload
        for value in payload.values():
            yield from _iter_json_objects(value)


def scrape_wellfound_jobs(query: str, location: str) -> list[dict]:
    html_text = _request_text(
        "https://wellfound.com/jobs",
        params={"q": query or None, "location": location or None},
    )
    if not html_text:
        logger.warning("Wellfound request returned no content for query='%s' location='%s'.", query, location)
        return []
    soup = _build_soup(html_text)
    jobs = []
    seen_links = set()

    if soup is None:
        return jobs

    for script in soup.select("script[type='application/ld+json'], script#__NEXT_DATA__"):
        raw_text = script.string or script.get_text(" ", strip=True)
        if not raw_text:
            continue
        try:
            payload = json.loads(raw_text)
        except json.JSONDecodeError:
            continue

        for candidate in _iter_json_objects(payload):
            title = candidate.get("title") or candidate.get("name") or ""
            link = candidate.get("url") or candidate.get("job_url") or candidate.get("jobUrl") or candidate.get("path") or ""
            if not title or not link:
                continue

            company_payload = candidate.get("hiringOrganization") or candidate.get("company") or candidate.get("startup") or {}
            if isinstance(company_payload, dict):
                company = (
                    company_payload.get("name")
                    or company_payload.get("company_name")
                    or company_payload.get("display_name")
                    or ""
                )
            else:
                company = str(company_payload or "")

            location_payload = candidate.get("jobLocation") or candidate.get("location") or candidate.get("locations") or candidate.get("location_names") or ""
            if isinstance(location_payload, list):
                location_text = ", ".join(
                    _normalize_whitespace(
                        (
                            value.get("addressLocality")
                            if isinstance(value, dict)
                            else str(value)
                        )
                    )
                    for value in location_payload
                    if value
                )
            elif isinstance(location_payload, dict):
                location_text = _normalize_whitespace(
                    location_payload.get("addressLocality")
                    or location_payload.get("name")
                    or ""
                )
            else:
                location_text = _normalize_whitespace(str(location_payload or ""))

            posted_raw = (
                candidate.get("datePosted")
                or candidate.get("posted_at")
                or candidate.get("listed_at")
                or candidate.get("created_at")
                or candidate.get("published_at")
            )

            normalized = _normalize_job(
                title=title,
                company=company,
                location=location_text or "Remote",
                link=urljoin("https://wellfound.com", link),
                source="Wellfound Public",
                platform="Wellfound",
                posted_raw=posted_raw,
                category="Manual Apply",
                apply_mode="simple_form",
                manual_reason="Wellfound applications typically continue on an external or multi-step flow.",
            )
            if normalized and normalized["link"] not in seen_links and _fit(normalized, query, location):
                jobs.append(normalized)
                seen_links.add(normalized["link"])

    return jobs


STABLE_SOURCE_HANDLERS: list[tuple[str, Callable[[str, str], list[dict]]]] = [
    ("LinkedIn Guest", scrape_linkedin_jobs),
    ("WeWorkRemotely RSS", scrape_weworkremotely_jobs),
    ("RemoteOK HTML", scrape_remoteok_jobs),
    ("Arbeitnow API", scrape_arbeitnow_jobs),
]
OPTIONAL_SOURCE_HANDLERS: list[tuple[str, Callable[[str, str], list[dict]]]] = []

if settings.enable_unstable_sources or settings.enable_wellfound_source:
    OPTIONAL_SOURCE_HANDLERS.append(("Wellfound Public", scrape_wellfound_jobs))
if settings.enable_unstable_sources or settings.enable_indeed_source:
    OPTIONAL_SOURCE_HANDLERS.append(("Indeed Public", scrape_indeed_jobs))
if settings.enable_unstable_sources or settings.enable_glassdoor_source:
    OPTIONAL_SOURCE_HANDLERS.append(("Glassdoor Public", scrape_glassdoor_jobs))


def _active_source_handlers() -> list[tuple[str, Callable[[str, str], list[dict]]]]:
    with _DISABLED_SOURCES_LOCK:
        disabled_sources = set(_DISABLED_SOURCES)
    return [
        (source_name, handler)
        for source_name, handler in [*STABLE_SOURCE_HANDLERS, *OPTIONAL_SOURCE_HANDLERS]
        if source_name not in disabled_sources
    ]


def _disable_source(source_name: str, reason: str) -> None:
    with _DISABLED_SOURCES_LOCK:
        if source_name in _DISABLED_SOURCES:
            return
        _DISABLED_SOURCES.add(source_name)
    logger.warning("Source '%s' disabled: %s", source_name, reason)


def _deduplicate_jobs(job_items: list[dict]) -> list[dict]:
    deduped = {}

    for item in job_items:
        existing = deduped.get(item["link"])
        if existing is None or (item.get("posted_ts") or 0) > (existing.get("posted_ts") or 0):
            deduped[item["link"]] = item

    return sorted(
        deduped.values(),
        key=lambda item: item.get("posted_ts") or 0,
        reverse=True,
    )


def deduplicate_jobs(job_items: list[dict]) -> list[dict]:
    return _deduplicate_jobs(job_items)


def filter_by_time(job_items: list[dict], time_filter: str | None) -> list[dict]:
    active_filter = (time_filter or "all").lower()
    if active_filter == "all":
        return job_items

    now = _utc_now()
    delta_map = {
        "24h": timedelta(days=1),
        "3d": timedelta(days=3),
        "7d": timedelta(days=7),
    }
    delta = delta_map.get(active_filter)
    if delta is None:
        return job_items

    filtered = []
    for item in job_items:
        posted_value = item.get("posted_ts")
        posted_at = parse_posted_datetime(posted_value)
        if posted_at is None:
            continue
        if now - posted_at <= delta:
            filtered.append(item)
    return filtered


def scrape_public_jobs(query: str, location: str, source: str = "all") -> dict:
    source_filter = (source or "all").strip().lower()
    aggregated_errors = []
    collected_jobs = []
    source_modes = {}
    available_handlers = _active_source_handlers()
    active_handlers = [
        (source_name, handler)
        for source_name, handler in available_handlers
        if source_filter == "all" or source_filter in source_name.lower()
    ]
    if source_filter == "all" and not active_handlers:
        active_handlers = available_handlers

    def _scrape_source_with_fallback(source_name: str, handler: Callable[[str, str], list[dict]]) -> dict:
        search_modes = [
            ("strict", query, location),
            ("no_location", query, ""),
            ("broad", "intern", ""),
        ]
        source_errors = []
        for mode_name, active_query, active_location in search_modes:
            try:
                _clear_request_failures()
                jobs = handler(active_query, active_location)
            except Exception as error:  # noqa: BLE001
                logger.warning("Source '%s' failed in %s mode: %s", source_name, mode_name, error)
                source_errors.append(
                    {
                        "source": source_name,
                        "mode": mode_name,
                        "error": str(error),
                    }
                )
                continue

            request_failures = _consume_request_failures()
            for failure in request_failures:
                source_errors.append(
                    {
                        "source": source_name,
                        "mode": mode_name,
                        "error": failure["reason"],
                    }
                )

            if jobs:
                return {
                    "source": source_name,
                    "mode": mode_name,
                    "jobs": jobs,
                    "errors": source_errors,
                }

            if request_failures:
                logger.warning(
                    "Source '%s' returned no jobs in %s mode after request failures.",
                    source_name,
                    mode_name,
                )
                if source_name == "Indeed Public":
                    _disable_source(source_name, "Indeed disabled due to blocking or repeated request failures.")
                    source_errors.append(
                        {
                            "source": source_name,
                            "mode": mode_name,
                            "error": "Indeed disabled due to blocking.",
                        }
                    )
                    break

        return {
            "source": source_name,
            "mode": "broad",
            "jobs": [],
            "errors": source_errors,
        }

    if not active_handlers:
        return {
            "mode": "broad",
            "query": query or "intern",
            "location": location,
            "jobs": [],
            "source_errors": [
                {
                    "source": source_filter or "all",
                    "mode": "broad",
                    "error": "No enabled sources matched the requested source filter.",
                }
            ],
            "source_modes": source_modes,
        }

    with ThreadPoolExecutor(max_workers=len(active_handlers)) as executor:
        futures = {
            executor.submit(_scrape_source_with_fallback, source_name, handler): source_name
            for source_name, handler in active_handlers
        }
        for future in as_completed(futures):
            source_name = futures[future]
            try:
                result = future.result()
            except Exception as error:  # noqa: BLE001
                logger.warning("Unhandled source failure for '%s': %s", source_name, error)
                source_modes[source_name] = "broad"
                aggregated_errors.append(
                    {
                        "source": source_name,
                        "mode": "broad",
                        "error": str(error),
                    }
                )
                continue

            source_modes[source_name] = result["mode"]
            aggregated_errors.extend(result["errors"])
            collected_jobs.extend(result["jobs"])

    deduped_jobs = _deduplicate_jobs(collected_jobs)
    if deduped_jobs:
        overall_mode = "strict"
        if any(mode == "broad" for mode in source_modes.values()):
            overall_mode = "broad"
        elif any(mode == "no_location" for mode in source_modes.values()):
            overall_mode = "no_location"
        return {
            "mode": overall_mode,
            "query": query,
            "location": location,
            "jobs": deduped_jobs,
            "source_errors": aggregated_errors,
            "source_modes": source_modes,
        }

    return {
        "mode": "broad",
        "query": query or "intern",
        "location": location,
        "jobs": [],
        "source_errors": aggregated_errors,
        "source_modes": source_modes,
    }
