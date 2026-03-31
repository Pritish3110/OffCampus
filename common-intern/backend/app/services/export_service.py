import json
from datetime import datetime
from typing import Iterable

from ..config import settings


def export_jobs(job_items: Iterable[dict]) -> dict:
    items = sorted(
        job_items,
        key=lambda item: (item.get("match_percentage") or 0, item.get("posted_ts") or 0, item["title"].lower(), item["company"].lower()),
        reverse=True,
    )

    with settings.job_links_text_file.open("w", encoding="utf-8") as text_file:
        for item in items:
            text_file.write(
                f"{item['title']} | {item['company']} | {item.get('category', 'Manual Apply')} | "
                f"{item.get('platform', item.get('source', 'Unknown'))} | {item.get('posted_label', 'Unknown')} | {item['link']}\n"
            )

    with settings.job_links_json_file.open("w", encoding="utf-8") as json_file:
        json.dump(items, json_file, indent=4, default=_json_default)

    return {
        "count": len(items),
        "text_path": str(settings.job_links_text_file),
        "json_path": str(settings.job_links_json_file),
    }


def read_exported_jobs() -> list[dict]:
    if settings.job_links_json_file.exists():
        try:
            with settings.job_links_json_file.open("r", encoding="utf-8") as json_file:
                payload = json.load(json_file)
            if isinstance(payload, list):
                return [
                    {
                        "title": item.get("title", ""),
                        "company": item.get("company", ""),
                        "location": item.get("location", ""),
                        "category": item.get("category", "Manual Apply"),
                        "link": item.get("link", ""),
                        "source": item.get("source", ""),
                        "platform": item.get("platform", ""),
                        "posted_at": item.get("posted_at"),
                        "posted_ts": item.get("posted_ts"),
                        "posted_label": item.get("posted_label", ""),
                        "status": item.get("status", "Not Applied"),
                        "relevance_score": item.get("relevance_score"),
                        "match_percentage": item.get("match_percentage"),
                        "apply_mode": item.get("apply_mode", "manual"),
                        "feasibility": item.get("feasibility", item.get("apply_mode", "manual")),
                        "manual_reason": item.get("manual_reason"),
                    }
                    for item in payload
                    if isinstance(item, dict)
                ]
        except (FileNotFoundError, json.JSONDecodeError):
            pass

    jobs = []

    try:
        with settings.job_links_text_file.open("r", encoding="utf-8") as text_file:
            for line in text_file:
                parts = [part.strip() for part in line.strip().split("|")]
                if len(parts) >= 6:
                    jobs.append(
                        {
                            "title": parts[0],
                            "company": parts[1],
                            "category": parts[2],
                            "platform": parts[3],
                            "posted_label": parts[4],
                            "link": parts[5],
                            "location": "",
                            "source": parts[3],
                            "status": "Not Applied",
                            "match_percentage": None,
                            "apply_mode": "manual",
                            "feasibility": "manual",
                            "manual_reason": None,
                        }
                    )
                elif len(parts) == 4:
                    jobs.append(
                        {
                            "title": parts[0],
                            "company": parts[1],
                            "category": parts[2],
                            "link": parts[3],
                            "status": "Not Applied",
                            "location": "",
                            "source": "",
                            "platform": "",
                            "posted_label": "",
                            "match_percentage": None,
                            "apply_mode": "manual",
                            "feasibility": "manual",
                            "manual_reason": None,
                        }
                    )
                elif len(parts) == 3:
                    jobs.append(
                        {
                            "title": parts[0],
                            "company": parts[1],
                            "category": "Manual Apply",
                            "link": parts[2],
                            "status": "Not Applied",
                            "location": "",
                            "source": "",
                            "platform": "",
                            "posted_label": "",
                            "match_percentage": None,
                            "apply_mode": "manual",
                            "feasibility": "manual",
                            "manual_reason": None,
                        }
                    )
    except FileNotFoundError:
        return []

    return jobs


def read_export_preview() -> dict:
    raw_text = ""
    items = read_exported_jobs()

    if settings.job_links_text_file.exists():
        raw_text = settings.job_links_text_file.read_text(encoding="utf-8")

    return {
        "text_path": str(settings.job_links_text_file),
        "json_path": str(settings.job_links_json_file),
        "raw_text": raw_text,
        "items": items,
    }


def _json_default(value):
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)
