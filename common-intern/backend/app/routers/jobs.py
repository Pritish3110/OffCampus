from collections import defaultdict

from fastapi import APIRouter, BackgroundTasks, Body, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from ..deps import get_current_user, get_db
from ..models import Application, ApplicationQuestion, AutomationLog, AutomationTask, Job, User
from ..schemas import (
    ApplyJobRequest,
    BookmarkRequest,
    EmailScanResponse,
    ExportPreviewResponse,
    ExportedJob,
    JobListResponse,
    JobRead,
    LogRead,
    PendingAnswersRequest,
    QueuedActionResponse,
    ScrapeRequest,
    StatusCounts,
    StatusResponse,
    TaskRead,
    TimelinePoint,
)
from ..services.automation import run_apply_task, run_resume_apply_task, run_scrape_task
from ..services.email_scanner import scan_email_updates
from ..services.export_service import read_export_preview, read_exported_jobs
from ..services.log_service import record_log
from ..services.task_service import create_task


router = APIRouter(tags=["jobs"])


def _user_job_query(db: Session, user_id: int):
    return db.query(Job).filter(Job.user_id == user_id)


@router.post("/scrape", response_model=QueuedActionResponse)
def scrape_jobs(
    background_tasks: BackgroundTasks,
    payload: ScrapeRequest | None = Body(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    title = payload.title if payload else None
    location = payload.location if payload else None
    task = create_task(db, current_user.id, "scrape", "Scrape queued.")
    record_log(db, current_user.id, "Scrape queued", level="INFO", task_id=task.id)
    background_tasks.add_task(run_scrape_task, current_user.id, task.id, title, location)
    return QueuedActionResponse(task=TaskRead.model_validate(task), message="Scraping started")


@router.post("/email/scan", response_model=EmailScanResponse)
def scan_email(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    record_log(db, current_user.id, "Email scan started", level="INFO")
    try:
        updates = scan_email_updates(db, current_user)
        record_log(db, current_user.id, f"Email scan complete: {len(updates)} updates", level="INFO")
        return EmailScanResponse(
            message="Email scan complete",
            updates=len(updates),
            items=updates,
        )
    except Exception as error:  # noqa: BLE001
        record_log(db, current_user.id, f"Email scan failure: {error}", level="ERROR")
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)) from error


@router.get("/jobs", response_model=list[ExportedJob])
def list_jobs(
    current_user: User = Depends(get_current_user),
):
    _ = current_user
    return [ExportedJob(**job) for job in read_exported_jobs()]


@router.get("/jobs/dashboard", response_model=JobListResponse)
def list_dashboard_jobs(
    status_filter: str | None = Query(default=None, alias="status"),
    bookmarked: bool | None = None,
    search: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = _user_job_query(db, current_user.id)

    if status_filter:
        query = query.filter(Job.status == status_filter)
    if bookmarked is not None:
        query = query.filter(Job.bookmarked == bookmarked)
    if search:
        like_value = f"%{search}%"
        query = query.filter((Job.title.ilike(like_value)) | (Job.company.ilike(like_value)))

    jobs = query.order_by(Job.updated_at.desc()).all()
    return JobListResponse(items=[JobRead.model_validate(job) for job in jobs], total=len(jobs))


@router.get("/jobs/export", response_model=list[ExportedJob])
def get_export_jobs(
    current_user: User = Depends(get_current_user),
):
    _ = current_user
    return [ExportedJob(**job) for job in read_exported_jobs()]


@router.get("/jobs/{job_id}", response_model=JobRead)
def get_job(
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    job = _user_job_query(db, current_user.id).filter(Job.id == job_id).first()
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")
    return JobRead.model_validate(job)


@router.post("/jobs/{job_id}/bookmark", response_model=JobRead)
def update_bookmark(
    job_id: int,
    payload: BookmarkRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    job = _user_job_query(db, current_user.id).filter(Job.id == job_id).first()
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")

    job.bookmarked = payload.bookmarked
    db.add(job)
    db.commit()
    db.refresh(job)
    return JobRead.model_validate(job)


@router.post("/apply", response_model=QueuedActionResponse)
def queue_apply(
    payload: ApplyJobRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    job = _user_job_query(db, current_user.id).filter(Job.id == payload.job_id).first()
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")

    task = create_task(db, current_user.id, "apply", f"Queued application for {job.title}.")
    record_log(db, current_user.id, f"Application queued for {job.title}.", task_id=task.id)
    background_tasks.add_task(run_apply_task, current_user.id, job.id, task.id)
    return QueuedActionResponse(task=TaskRead.model_validate(task), message="Application task started.")


@router.post("/applications/{application_id}/respond", response_model=QueuedActionResponse)
def answer_pending_questions(
    application_id: int,
    payload: PendingAnswersRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    application = (
        db.query(Application)
        .filter(Application.id == application_id, Application.user_id == current_user.id)
        .first()
    )
    if application is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found.")

    for answer in payload.answers:
        question = (
            db.query(ApplicationQuestion)
            .filter(
                ApplicationQuestion.id == answer.question_id,
                ApplicationQuestion.application_id == application.id,
            )
            .first()
        )
        if question is None:
            continue
        question.response = answer.response
        question.status = "answered"
        db.add(question)

    application.status = "Pending"
    db.add(application)
    db.commit()

    task = create_task(db, current_user.id, "resume_apply", "Queued follow-up application.")
    record_log(db, current_user.id, "Resume application queued after answering questions.", task_id=task.id)
    background_tasks.add_task(run_resume_apply_task, current_user.id, application.id, task.id)
    return QueuedActionResponse(task=TaskRead.model_validate(task), message="Application resume task started.")


@router.post("/applications/{application_id}/retry", response_model=QueuedActionResponse)
def retry_application(
    application_id: int,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    application = (
        db.query(Application)
        .filter(Application.id == application_id, Application.user_id == current_user.id)
        .first()
    )
    if application is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found.")

    task = create_task(db, current_user.id, "retry_apply", "Retrying failed application.")
    record_log(db, current_user.id, f"Retry queued for application {application.id}.", task_id=task.id)
    background_tasks.add_task(run_apply_task, current_user.id, application.job_id, task.id)
    return QueuedActionResponse(task=TaskRead.model_validate(task), message="Retry task started.")


@router.get("/status", response_model=StatusResponse)
def get_status(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    jobs = _user_job_query(db, current_user.id).all()
    applications = (
        db.query(Application)
        .filter(Application.user_id == current_user.id)
        .order_by(Application.timestamp.desc())
        .limit(50)
        .all()
    )
    tasks = (
        db.query(AutomationTask)
        .filter(AutomationTask.user_id == current_user.id)
        .order_by(AutomationTask.updated_at.desc())
        .limit(20)
        .all()
    )
    pending_questions = (
        db.query(ApplicationQuestion)
        .join(Application, Application.id == ApplicationQuestion.application_id)
        .filter(Application.user_id == current_user.id, ApplicationQuestion.status == "pending")
        .order_by(ApplicationQuestion.created_at.asc())
        .all()
    )

    counts = StatusCounts(
        total_jobs=len(jobs),
        applied=sum(1 for job in jobs if job.status == "Applied"),
        pending=sum(1 for job in jobs if job.status == "Pending"),
        skipped=sum(1 for job in jobs if job.status == "Skipped"),
        failed=sum(1 for job in jobs if job.status == "Failed"),
        bookmarked=sum(1 for job in jobs if job.bookmarked),
        manual_required=sum(1 for job in jobs if job.status == "Manual Apply Required"),
        in_review=sum(1 for job in jobs if job.status == "In Review"),
        rejected=sum(1 for job in jobs if job.status == "Rejected"),
        interview=sum(1 for job in jobs if job.status == "Interview"),
        offer=sum(1 for job in jobs if job.status == "Offer"),
    )

    return StatusResponse(
        counts=counts,
        applications=applications,
        tasks=tasks,
        pending_questions=pending_questions,
    )


@router.get("/analytics/timeline", response_model=list[TimelinePoint])
def application_timeline(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    applications = (
        db.query(Application)
        .filter(Application.user_id == current_user.id)
        .order_by(Application.timestamp.asc())
        .all()
    )

    grouped = defaultdict(lambda: {"Applied": 0, "In Review": 0, "Rejected": 0, "Interview": 0, "Offer": 0})
    for application in applications:
        label = application.timestamp.strftime("%Y-%m-%d")
        normalized_status = application.status if application.status in grouped[label] else "In Review"
        grouped[label][normalized_status] += 1

    return [
        TimelinePoint(
            label=label,
            applied=counts["Applied"],
            in_review=counts["In Review"],
            rejected=counts["Rejected"],
            interview=counts["Interview"],
            offer=counts["Offer"],
        )
        for label, counts in sorted(grouped.items())
    ]


@router.get("/logs", response_model=list[LogRead])
def recent_logs(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    logs = (
        db.query(AutomationLog)
        .filter(AutomationLog.user_id == current_user.id)
        .order_by(AutomationLog.created_at.desc())
        .limit(50)
        .all()
    )
    return [
        LogRead(
            id=log.id,
            user_id=log.user_id,
            task_id=log.task_id,
            type=log.level.upper(),
            message=log.message,
            timestamp=log.created_at,
        )
        for log in logs
    ]


@router.get("/jobs/export/preview", response_model=ExportPreviewResponse)
def get_export_file_preview(
    current_user: User = Depends(get_current_user),
):
    _ = current_user
    return ExportPreviewResponse(**read_export_preview())
