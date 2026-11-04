import threading

import requests

from ..config import settings
from ..database import SessionLocal
from .log_service import record_log


def _build_payload(job_item: dict, reason: str | None = None) -> dict:
    payload = {
        "job_link": job_item.get("link"),
        "title": job_item.get("title"),
        "company": job_item.get("company"),
    }
    if reason:
        payload["reason"] = reason
    return payload


def _trigger_uipath_worker(user_id: int, job_item: dict, reason: str | None = None, task_id: int | None = None) -> None:
    if not settings.uipath_api_url:
        return

    db = SessionLocal()
    try:
        headers = {"Content-Type": "application/json"}
        if settings.uipath_api_token:
            headers["Authorization"] = f"Bearer {settings.uipath_api_token}"

        response = requests.post(
            settings.uipath_api_url,
            json=_build_payload(job_item, reason=reason),
            headers=headers,
            timeout=settings.uipath_request_timeout_seconds,
        )
        response.raise_for_status()
        record_log(
            db,
            user_id,
            f"UiPath handoff queued for {job_item.get('title', 'job')}.",
            level="INFO",
            task_id=task_id,
        )
    except Exception as error:  # noqa: BLE001
        record_log(
            db,
            user_id,
            f"UiPath handoff failed for {job_item.get('title', 'job')}: {error}",
            level="ERROR",
            task_id=task_id,
        )
    finally:
        db.close()


def trigger_uipath_async(user_id: int, job_item: dict, reason: str | None = None, task_id: int | None = None) -> bool:
    if not settings.uipath_api_url:
        return False

    thread = threading.Thread(
        target=_trigger_uipath_worker,
        args=(user_id, job_item, reason, task_id),
        daemon=True,
    )
    thread.start()
    return True
