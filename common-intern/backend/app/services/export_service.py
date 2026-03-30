import json
from typing import Iterable

from ..config import settings


def export_jobs(job_items: Iterable[dict]) -> dict:
    items = sorted(job_items, key=lambda item: (item["title"].lower(), item["company"].lower()))

    with settings.job_links_text_file.open("w", encoding="utf-8") as text_file:
        for item in items:
            text_file.write(f"{item['title']} | {item['company']} | {item['link']}\n")

    with settings.job_links_json_file.open("w", encoding="utf-8") as json_file:
        json.dump(items, json_file, indent=4)

    return {
        "count": len(items),
        "text_path": str(settings.job_links_text_file),
        "json_path": str(settings.job_links_json_file),
    }


def read_exported_jobs() -> list[dict]:
    jobs = []

    try:
        with settings.job_links_text_file.open("r", encoding="utf-8") as text_file:
            for line in text_file:
                parts = [part.strip() for part in line.strip().split("|")]
                if len(parts) == 3:
                    jobs.append(
                        {
                            "title": parts[0],
                            "company": parts[1],
                            "link": parts[2],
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
