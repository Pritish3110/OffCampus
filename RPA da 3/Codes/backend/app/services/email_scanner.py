import email
import imaplib
import os
import re
from datetime import datetime
from email.header import decode_header
from email.utils import parseaddr

from ..database import SessionLocal
from ..models import Application, Job, User
from ..security import decrypt_secret
from .log_service import record_log
from .task_service import update_task


IMAP_HOST = os.getenv("EMAIL_IMAP_HOST", "imap.gmail.com")
IMAP_PORT = int(os.getenv("EMAIL_IMAP_PORT", "993"))
MAX_EMAILS_TO_SCAN = int(os.getenv("EMAIL_SCAN_MAX_MESSAGES", "40"))
STATUS_PATTERNS = [
    ("Offer", re.compile(r"\b(offer|offer letter|compensation|joining date)\b", re.IGNORECASE)),
    ("Interview", re.compile(r"\b(interview|phone screen|technical round|schedule a call|meeting invite)\b", re.IGNORECASE)),
    ("Rejected", re.compile(r"\b(rejected|not selected|no longer moving forward|unfortunately)\b", re.IGNORECASE)),
    ("In Review", re.compile(r"\b(in review|under review|application viewed|application update)\b", re.IGNORECASE)),
    ("Applied", re.compile(r"\b(application received|application submitted|thanks for applying|application confirmation)\b", re.IGNORECASE)),
]
STATUS_PRIORITY = {
    "Skipped": 0,
    "Failed": 1,
    "Not Applied": 2,
    "Manual Apply Required": 3,
    "Manual Required": 3,
    "Pending": 4,
    "Applied": 5,
    "In Review": 6,
    "Interview": 7,
    "Rejected": 8,
    "Offer": 9,
}


def _decode_value(raw_value) -> str:
    if not raw_value:
        return ""

    parts = []
    for value, encoding in decode_header(raw_value):
        if isinstance(value, bytes):
            parts.append(value.decode(encoding or "utf-8", errors="ignore"))
        else:
            parts.append(value)
    return "".join(parts)


def _extract_message_text(message) -> str:
    chunks = [_decode_value(message.get("subject")), _decode_value(message.get("from"))]
    html_chunks = []

    if message.is_multipart():
        for part in message.walk():
            content_type = part.get_content_type()
            disposition = str(part.get("Content-Disposition") or "")
            if "attachment" in disposition.lower():
                continue
            if content_type == "text/plain":
                payload = part.get_payload(decode=True) or b""
                charset = part.get_content_charset() or "utf-8"
                chunks.append(payload.decode(charset, errors="ignore"))
            elif content_type == "text/html":
                payload = part.get_payload(decode=True) or b""
                charset = part.get_content_charset() or "utf-8"
                html_chunks.append(payload.decode(charset, errors="ignore"))
    else:
        payload = message.get_payload(decode=True) or b""
        charset = message.get_content_charset() or "utf-8"
        content = payload.decode(charset, errors="ignore")
        if message.get_content_type() == "text/html":
            html_chunks.append(content)
        else:
            chunks.append(content)

    if html_chunks:
        cleaned_html = " ".join(re.sub(r"<[^>]+>", " ", html) for html in html_chunks)
        chunks.append(cleaned_html)

    return " ".join(chunk for chunk in chunks if chunk).lower()


def _detect_status(message_text: str) -> str | None:
    for status, pattern in STATUS_PATTERNS:
        if pattern.search(message_text):
            return status
    return None


def _extract_sender_domain(message) -> str:
    raw_sender = _decode_value(message.get("from"))
    _, email_address = parseaddr(raw_sender)
    domain = email_address.split("@")[-1].lower().strip()
    return domain


def _normalize_text(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip().lower())


def _score_job_match(job: Job, message_text: str) -> int:
    score = 0
    normalized_title = _normalize_text(job.title)
    normalized_company = _normalize_text(job.company)

    if normalized_title and normalized_title in message_text:
        score += 4
    else:
        score += sum(1 for token in normalized_title.split() if len(token) > 3 and token in message_text)

    if normalized_company and normalized_company in message_text:
        score += 3
    else:
        score += sum(1 for token in normalized_company.split() if len(token) > 3 and token in message_text)

    if job.link and job.link.lower() in message_text:
        score += 2

    return score


def _matches_company_domain(sender_domain: str, company_name: str) -> bool:
    if not sender_domain or not company_name:
        return False

    normalized_sender = sender_domain.lower()
    root_domain = normalized_sender.split(".")[0]
    company_tokens = [
        token
        for token in re.findall(r"[a-z0-9]+", company_name.lower())
        if len(token) > 2
    ]
    return any(token in root_domain or root_domain in token for token in company_tokens)


def _find_best_job_match(db, user_id: int, message_text: str) -> Job | None:
    best_job = None
    best_score = 0

    for job in db.query(Job).filter(Job.user_id == user_id).all():
        score = _score_job_match(job, message_text)
        if score > best_score:
            best_job = job
            best_score = score

    return best_job if best_score > 0 else None


def _should_update_status(current_status: str, new_status: str) -> bool:
    return STATUS_PRIORITY.get(new_status, 0) >= STATUS_PRIORITY.get(current_status, 0)


def _upsert_application(db, user_id: int, job: Job, new_status: str) -> None:
    application = (
        db.query(Application)
        .filter(Application.user_id == user_id, Application.job_id == job.id)
        .order_by(Application.timestamp.desc())
        .first()
    )

    if application is None:
        application = Application(
            user_id=user_id,
            job_id=job.id,
            status=new_status,
            notes="Updated from LinkedIn email scan.",
            timestamp=datetime.utcnow(),
        )
        db.add(application)
        return

    application.status = new_status
    application.notes = "Updated from LinkedIn email scan."
    application.timestamp = datetime.utcnow()
    db.add(application)


def _friendly_imap_login_error(error: Exception) -> str:
    message = str(error)
    normalized = message.lower()

    if "application-specific password required" in normalized or "app password" in normalized:
        return "Gmail requires an App Password for IMAP. Save a Gmail App Password in your profile instead of your normal Gmail password."
    if "authentication failed" in normalized or "invalid credentials" in normalized:
        return "IMAP login failed. Double-check the email address and App Password saved in your profile."
    return f"IMAP login failed: {message}"


def scan_email_updates(db, user: User) -> dict:
    profile = user.profile
    if profile is None or not profile.email_scan_enabled:
        raise RuntimeError("Email scanning is disabled in your profile.")
    if not profile.email_scan_address or not profile.email_scan_password_encrypted:
        raise RuntimeError("Add your Gmail address and app password before scanning email.")

    mailbox = imaplib.IMAP4_SSL(IMAP_HOST, IMAP_PORT)
    updated_jobs = []
    scanned_messages = 0

    try:
        try:
            mailbox.login(profile.email_scan_address, decrypt_secret(profile.email_scan_password_encrypted))
        except imaplib.IMAP4.error as error:
            raise RuntimeError(_friendly_imap_login_error(error)) from error
        mailbox.select("INBOX")
        status, payload = mailbox.search(None, "ALL")
        if status != "OK":
            raise RuntimeError("Unable to search inbox.")

        message_ids = payload[0].split()[-MAX_EMAILS_TO_SCAN:]
        for message_id in reversed(message_ids):
            fetch_status, message_data = mailbox.fetch(message_id, "(RFC822)")
            if fetch_status != "OK" or not message_data or not message_data[0]:
                continue

            scanned_messages += 1
            raw_message = message_data[0][1]
            message = email.message_from_bytes(raw_message)
            message_text = _extract_message_text(message)

            job = _find_best_job_match(db, user.id, message_text)
            sender_domain = _extract_sender_domain(message)
            if job is None:
                if not sender_domain.endswith("linkedin.com"):
                    continue
            elif not (
                sender_domain.endswith("linkedin.com")
                or _matches_company_domain(sender_domain, job.company)
            ):
                continue

            detected_status = _detect_status(message_text)
            if detected_status is None or job is None or not _should_update_status(job.status, detected_status):
                continue

            job.status = detected_status
            if detected_status in {"Applied", "In Review", "Interview", "Offer", "Rejected"} and job.applied_date is None:
                job.applied_date = datetime.utcnow()
            job.last_error = None
            db.add(job)
            _upsert_application(db, user.id, job, detected_status)
            updated_jobs.append(job)

        profile.email_scan_last_scanned_at = datetime.utcnow()
        db.add(profile)
        db.commit()
    finally:
        try:
            mailbox.logout()
        except Exception:  # noqa: BLE001
            pass

    return {
        "scanned_messages": scanned_messages,
        "updated_jobs": len(updated_jobs),
    }


def run_email_scan_task(user_id: int, task_id: int) -> None:
    db = SessionLocal()

    try:
        user = db.query(User).filter(User.id == user_id).first()
        if user is None:
            return

        record_log(db, user_id, "Email scan started", level="INFO", task_id=task_id)
        update_task(db, task_id, "running", "Scanning LinkedIn emails for status updates.")
        results = scan_email_updates(db, user)
        detail = (
            f"Scanned {results['scanned_messages']} messages and updated "
            f"{results['updated_jobs']} jobs from email."
        )
        update_task(db, task_id, "completed", detail)
        record_log(db, user_id, detail, level="INFO", task_id=task_id)
    except Exception as error:  # noqa: BLE001
        update_task(db, task_id, "failed", str(error))
        record_log(db, user_id, f"Email scan failure: {error}", level="ERROR", task_id=task_id)
    finally:
        db.close()
