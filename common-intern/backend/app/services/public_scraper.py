from __future__ import annotations

import logging
import random
import re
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

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}
RELATIVE_POSTED_PATTERN = re.compile(
    r"(?P<value>\d+)\s*(?P<unit>minute|hour|day|week|month)s?\s+ago",
    re.IGNORECASE,
)
WORD_PATTERN = re.compile(r"\s+")
QUERY_TOKEN_PATTERN = re.compile(r"[a-zA-Z][a-zA-Z0-9+#.\-]{1,}")
REQUEST_TIMEOUT_SECONDS = 10
REQUEST_RETRIES = 3


def _utc_now() -> datetime:
    return datetime.utcnow().replace(tzinfo=timezone.utc)


def _normalize_whitespace(value: str) -> str:
    return WORD_PATTERN.sub(" ", unescape(value or "")).strip()


def _strip_tags(value: str) -> str:
    return _normalize_whitespace(re.sub(r"<[^>]+>", " ", value or ""))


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
    time.sleep(random.uniform(0.5, 1.5))


def detect_platform(link: str) -> str:
    value = (link or "").lower()
    mapping = {
        "linkedin.com/jobs/view": "LinkedIn",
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
        return "easy_apply"
    if any(token in value for token in ["greenhouse", "lever", "smartrecruiters"]):
        return "simple_form"
    if any(token in value for token in ["workday", "taleo", "icims"]):
        return "manual"
    return "simple_form"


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


def _request(url: str, params: dict | None = None) -> requests.Response:
    last_error = None
    for attempt in range(1, REQUEST_RETRIES + 1):
        try:
            _rate_limit_pause()
            response = requests.get(
                url,
                headers=DEFAULT_HEADERS,
                params=params,
                timeout=REQUEST_TIMEOUT_SECONDS,
                allow_redirects=True,
            )
            response.raise_for_status()
            return response
        except requests.RequestException as error:
            last_error = error
            logger.warning("Request failed for %s on attempt %s/%s: %s", url, attempt, REQUEST_RETRIES, error)
            if attempt == REQUEST_RETRIES:
                break

    if last_error is not None:
        raise last_error
    raise RuntimeError(f"Request failed for {url}")


def _request_text(url: str, params: dict | None = None) -> str:
    return _request(url, params=params).text


def _request_json(url: str, params: dict | None = None) -> dict | list:
    return _request(url, params=params).json()


def _classify_linkedin_listing(link: str) -> tuple[str, str, str | None]:
    feasibility = feasibility_for_link(link)
    if feasibility == "easy_apply":
        return "Easy Apply", "easy_apply", None
    if feasibility == "simple_form":
        return "Manual Apply", "simple_form", "LinkedIn listing may require an external application flow."
    return "Manual Apply", "manual", "LinkedIn listing requires manual follow-up."


def _extract_linked_html_jobs(html_text: str) -> list[dict]:
    blocks = re.findall(
        r"<li[^>]*>(.*?)</li>",
        html_text,
        flags=re.IGNORECASE | re.DOTALL,
    )
    jobs = []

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
        if normalized:
            jobs.append(normalized)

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
    root = ET.fromstring(xml_text)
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
    rows = re.findall(r"<tr[^>]*class=\"[^\"]*job[^\"]*\"[^>]*>(.*?)</tr>", html_text, flags=re.IGNORECASE | re.DOTALL)
    jobs = []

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
    cards = re.findall(r"<div[^>]*class=\"[^\"]*job_seen_beacon[^\"]*\"[^>]*>(.*?)</div>\s*</div>", html_text, flags=re.IGNORECASE | re.DOTALL)
    jobs = []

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
    cards = re.findall(
        r"<li[^>]*class=\"[^\"]*react-job-listing[^\"]*\"[^>]*>(.*?)</li>",
        html_text,
        flags=re.IGNORECASE | re.DOTALL,
    )
    jobs = []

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


SOURCE_HANDLERS: list[tuple[str, Callable[[str, str], list[dict]]]] = [
    ("LinkedIn Guest", scrape_linkedin_jobs),
    ("WeWorkRemotely RSS", scrape_weworkremotely_jobs),
    ("RemoteOK HTML", scrape_remoteok_jobs),
    ("Arbeitnow API", scrape_arbeitnow_jobs),
    ("Indeed Public", scrape_indeed_jobs),
    ("Glassdoor Public", scrape_glassdoor_jobs),
]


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
    search_modes = [
        ("strict", query, location),
        ("no_location", query, ""),
        ("broad", "intern", ""),
    ]

    source_filter = (source or "all").strip().lower()
    aggregated_errors = []
    for mode_name, active_query, active_location in search_modes:
        collected_jobs = []
        active_handlers = [
            (source_name, handler)
            for source_name, handler in SOURCE_HANDLERS
            if source_filter == "all" or source_filter in source_name.lower()
        ] or SOURCE_HANDLERS
        with ThreadPoolExecutor(max_workers=len(active_handlers)) as executor:
            futures = {
                executor.submit(handler, active_query, active_location): source_name
                for source_name, handler in active_handlers
            }
            for future in as_completed(futures):
                source_name = futures[future]
                try:
                    collected_jobs.extend(future.result())
                except Exception as error:  # noqa: BLE001
                    logger.warning("Source '%s' failed in %s mode: %s", source_name, mode_name, error)
                    aggregated_errors.append(
                        {
                            "source": source_name,
                            "mode": mode_name,
                            "error": str(error),
                        }
                    )
                    continue

        deduped_jobs = _deduplicate_jobs(collected_jobs)
        if deduped_jobs:
            return {
                "mode": mode_name,
                "query": active_query,
                "location": active_location,
                "jobs": deduped_jobs,
                "source_errors": aggregated_errors,
            }

    return {
        "mode": "broad",
        "query": "intern",
        "location": "",
        "jobs": [],
        "source_errors": aggregated_errors,
    }
