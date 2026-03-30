import email
import imaplib
import re
from datetime import datetime
from email.header import decode_header
from email.utils import parsedate_to_datetime

from sqlalchemy.orm import Session

from ..config import settings
from ..models import Application, Job, User
from ..security import decrypt_secret


SCAN_KEYWORDS = ("application", "interview", "rejected", "offer", "review")
STATUS_PATTERNS = [
    ("Offer", ("offer", "offer letter", "job offer")),
    ("Interview", ("interview", "technical round", "recruiter screen")),
    ("Rejected", ("rejected", "not moving forward", "unfortunately", "declined")),
    ("In Review", ("in review", "under review", "under consideration", "reviewing your application")),
    ("Applied", ("application received", "application submitted", "thanks for applying", "your application")),
]


def _decode_header_value(raw_value: str | None) -> str:
    if not raw_value:
        return ""

    decoded_parts = decode_header(raw_value)
    output = []
    for value, encoding in decoded_parts:
        if isinstance(value, bytes):
            output.append(value.decode(encoding or "utf-8", errors="ignore"))
        else:
            output.append(value)
    return "".join(output).strip()


def _extract_message_text(message: email.message.Message) -> str:
    if message.is_multipart():
        parts = []
        for part in message.walk():
            content_type = part.get_content_type()
            content_disposition = str(part.get("Content-Disposition") or "")
            if "attachment" in content_disposition.lower():
                continue
            if content_type in {"text/plain", "text/html"}:
                payload = part.get_payload(decode=True) or b""
                charset = part.get_content_charset() or "utf-8"
                parts.append(payload.decode(charset, errors="ignore"))
        return "\n".join(parts)

    payload = message.get_payload(decode=True) or b""
    charset = message.get_content_charset() or "utf-8"
    return payload.decode(charset, errors="ignore")


def _infer_status(content: str) -> str | None:
    lowered = content.lower()
    for status, patterns in STATUS_PATTERNS:
        if any(pattern in lowered for pattern in patterns):
            return status
    return None


def _extract_company_hint(content: str) -> str:
    patterns = [
        r"at\s+([A-Z][A-Za-z0-9&.,'\- ]{2,80})",
        r"with\s+([A-Z][A-Za-z0-9&.,'\- ]{2,80})",
        r"from\s+([A-Z][A-Za-z0-9&.,'\- ]{2,80})",
    ]
    for pattern in patterns:
        match = re.search(pattern, content)
        if match:
            return match.group(1).strip()
    return ""


def _match_job(jobs: list[Job], subject: str, body: str) -> Job | None:
    content = f"{subject}\n{body}".lower()
    best_match = None
    best_score = 0
    company_hint = _extract_company_hint(subject) or _extract_company_hint(body)

    for job in jobs:
        title = job.title.lower().strip()
        company = job.company.lower().strip()
        score = 0

        if title and title in content:
            score += 4
        elif title and any(token for token in title.split() if len(token) > 4 and token in content):
            score += 2

        if company and company in content:
            score += 3
        elif company_hint and company and company_hint.lower() in company:
            score += 2

        if score > best_score:
            best_score = score
            best_match = job

    return best_match if best_score >= 3 else None


def _get_or_create_application(db: Session, user_id: int, job_id: int, status: str, timestamp: datetime) -> Application:
    application = (
        db.query(Application)
        .filter(Application.user_id == user_id, Application.job_id == job_id)
        .order_by(Application.timestamp.desc())
        .first()
    )
    if application:
        return application

    application = Application(user_id=user_id, job_id=job_id, status=status, timestamp=timestamp)
    db.add(application)
    db.flush()
    return application


def scan_email_updates(db: Session, user: User) -> list[dict]:
    if not user.gmail_email or not user.gmail_password_encrypted:
        raise RuntimeError("Configure Gmail email and app password in your profile before scanning.")

    mailbox = None
    updates = []
    seen_updates = set()

    try:
        mailbox = imaplib.IMAP4_SSL(settings.gmail_imap_host, settings.gmail_imap_port)
        mailbox.login(user.gmail_email, decrypt_secret(user.gmail_password_encrypted))
        mailbox.select("INBOX")

        status, payload = mailbox.search(None, "ALL")
        if status != "OK":
            return []

        message_ids = payload[0].split()[-settings.email_scan_message_limit :]
        jobs = db.query(Job).filter(Job.user_id == user.id).all()

        for message_id in reversed(message_ids):
            fetch_status, message_data = mailbox.fetch(message_id, "(RFC822)")
            if fetch_status != "OK" or not message_data or not message_data[0]:
                continue

            raw_message = message_data[0][1]
            parsed_message = email.message_from_bytes(raw_message)
            subject = _decode_header_value(parsed_message.get("Subject"))
            sender = _decode_header_value(parsed_message.get("From"))
            body = _extract_message_text(parsed_message)
            content = f"{sender}\n{subject}\n{body}".lower()

            if "linkedin" not in content and not any(keyword in content for keyword in SCAN_KEYWORDS):
                continue

            detected_status = _infer_status(content)
            if not detected_status:
                continue

            job = _match_job(jobs, subject, body)
            if job is None:
                continue

            dedupe_key = (job.id, detected_status, subject.strip().lower())
            if dedupe_key in seen_updates:
                continue
            seen_updates.add(dedupe_key)

            parsed_timestamp = parsedate_to_datetime(parsed_message.get("Date")) if parsed_message.get("Date") else None
            timestamp = parsed_timestamp.replace(tzinfo=None) if parsed_timestamp else datetime.utcnow()

            job.status = detected_status
            if detected_status in {"Applied", "In Review", "Interview", "Offer", "Rejected"} and job.applied_date is None:
                job.applied_date = timestamp
            db.add(job)

            application = _get_or_create_application(db, user.id, job.id, detected_status, timestamp)
            application.status = detected_status
            application.notes = f"Updated from Gmail scan: {subject[:240]}"
            application.timestamp = timestamp
            db.add(application)

            updates.append(
                {
                    "title": job.title,
                    "company": job.company,
                    "status": detected_status,
                    "subject": subject,
                    "timestamp": timestamp.isoformat(),
                }
            )

        db.commit()
        return updates
    finally:
        if mailbox is not None:
            try:
                mailbox.logout()
            except Exception:  # noqa: BLE001
                pass
