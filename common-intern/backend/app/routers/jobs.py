from collections import defaultdict
import threading
from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Body, Depends, HTTPException, Query, status
from sqlalchemy import desc, func
from sqlalchemy.orm import Session

from ..config import settings
from ..deps import get_current_user, get_db
from ..models import Application, ApplicationQuestion, AutomationLog, AutomationTask, Job, JobRecommendation, User
from ..schemas import (
    ApplyJobRequest,
    BookmarkRequest,
    ExportPreviewResponse,
    ExportedJob,
    JobListResponse,
    JobRecommendationRead,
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
from ..services.email_scanner import run_email_scan_task
from ..services.export_service import read_export_preview, read_exported_jobs
from ..services.log_service import record_log
from ..services.public_scraper import filter_by_time, scrape_public_jobs
from ..services.resume_analysis import analyze_resume, build_recommendations
from ..services.task_service import create_task, update_task
from ..services.uipath_service import trigger_uipath_async


router = APIRouter(tags=["jobs"])


def _user_job_query(db: Session, user_id: int):
    return db.query(Job).filter(Job.user_id == user_id)


def _launch_worker(target, *args) -> None:
    thread = threading.Thread(target=target, args=args, daemon=True)
    thread.start()


def _sort_jobs_for_display(items: list[Job], sort_by: str | None):
    if sort_by == "recency":
        return sorted(items, key=lambda job: (job.posted_ts or 0, job.updated_at), reverse=True)

    recommended_threshold = int(settings.job_score_threshold * 100)
    return sorted(
        items,
        key=lambda job: (
            1 if (job.match_percentage or 0) >= recommended_threshold else 0,
            (job.match_percentage or 0) if (job.match_percentage or 0) >= recommended_threshold else 0,
            job.posted_ts or 0,
            job.updated_at,
        ),
        reverse=True,
    )


def _filter_by_platform(items: list[dict], platform: str | None) -> list[dict]:
    normalized_platform = (platform or "all").strip().lower()
    if normalized_platform in {"", "all"}:
        return items

    return [
        item
        for item in items
        if (item.get("platform") or item.get("source") or "").strip().lower() == normalized_platform
    ]


def _is_easy_apply_candidate(job: Job) -> bool:
    return (job.feasibility or job.apply_mode or "").lower() == "easy_apply"


def _is_linkedin_job(job: Job) -> bool:
    return "linkedin.com/jobs/view" in (job.link or "").lower()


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
    _launch_worker(run_scrape_task, current_user.id, task.id, title, location)
    return QueuedActionResponse(task=TaskRead.model_validate(task), message="Scraping started")


@router.get("/jobs", response_model=list[ExportedJob])
def list_jobs(
    platform: str | None = Query(default="all"),
    current_user: User = Depends(get_current_user),
):
    _ = current_user
    items = _filter_by_platform(read_exported_jobs(), platform)
    return [ExportedJob(**job) for job in items]


@router.get("/jobs/dashboard", response_model=JobListResponse)
def list_dashboard_jobs(
    status_filter: str | None = Query(default=None, alias="status"),
    category_filter: str | None = Query(default=None, alias="category"),
    platform_filter: str | None = Query(default=None, alias="platform"),
    bookmarked: bool | None = None,
    search: str | None = None,
    min_score: float | None = None,
    sort_by: str | None = Query(default=None),
    time_filter: str = Query(default="all"),
    recommended_only: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = _user_job_query(db, current_user.id)

    if status_filter:
        query = query.filter(Job.status == status_filter)
    if category_filter:
        query = query.filter(Job.category == category_filter)
    if platform_filter:
        query = query.filter(func.lower(Job.platform) == platform_filter.strip().lower())
    if bookmarked is not None:
        query = query.filter(Job.bookmarked == bookmarked)
    if search:
        like_value = f"%{search}%"
        query = query.filter((Job.title.ilike(like_value)) | (Job.company.ilike(like_value)))
    if min_score is not None:
        query = query.filter(Job.relevance_score >= min_score)
    if recommended_only:
        query = query.join(JobRecommendation, JobRecommendation.job_id == Job.id).filter(JobRecommendation.user_id == current_user.id)

    jobs = query.all()
    if time_filter and time_filter != "all":
        now_ts = int(datetime.now(timezone.utc).timestamp())
        delta_map = {
            "24h": 24 * 60 * 60,
            "3d": 3 * 24 * 60 * 60,
            "7d": 7 * 24 * 60 * 60,
        }
        window = delta_map.get(time_filter)
        if window is not None:
            jobs = [job for job in jobs if job.posted_ts and (now_ts - job.posted_ts) <= window]

    jobs = _sort_jobs_for_display(jobs, sort_by)
    return JobListResponse(items=[JobRead.model_validate(job) for job in jobs], total=len(jobs))


@router.get("/jobs/discover")
def discover_jobs(
    q: str | None = Query(default=None),
    location: str | None = Query(default=None),
    source: str = Query(default="all"),
    limit: int = Query(default=60, ge=1, le=300),
    time_filter: str = Query(default="all"),
    current_user: User = Depends(get_current_user),
):
    profile = current_user.profile
    active_query = (q or (profile.preferred_title if profile else "") or "intern").strip()
    active_location = (location or (profile.preferred_location if profile else "") or "").strip()
    resume_analysis = analyze_resume(
        profile.resume_path if profile else None,
        fallback_query=active_query,
    )
    results = scrape_public_jobs(active_query, active_location, source=source)
    filtered_jobs = filter_by_time(results["jobs"], time_filter)
    scored_jobs, _ = build_recommendations(filtered_jobs, resume_analysis)
    sorted_jobs = sorted(
        scored_jobs,
        key=lambda item: (item.get("match_percentage") or 0, item.get("posted_ts") or 0),
        reverse=True,
    )[:limit]
    return {
        "jobs": sorted_jobs,
        "count": len(sorted_jobs),
        "errors": results.get("source_errors", []),
        "used": {
            "q": active_query,
            "location": active_location,
            "mode": results.get("mode", "strict"),
            "source": source,
            "time_filter": time_filter,
        },
    }


@router.get("/jobs/recommendations", response_model=list[JobRecommendationRead])
def list_recommendations(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    recommendations = (
        db.query(JobRecommendation)
        .filter(JobRecommendation.user_id == current_user.id)
        .order_by(JobRecommendation.score.desc(), JobRecommendation.created_at.desc())
        .all()
    )
    return [
        JobRecommendationRead(
            id=item.id,
            user_id=item.user_id,
            job_id=item.job_id,
            score=item.score,
            reasons_json=item.reasons_json,
            created_at=item.created_at,
            job=JobRead.model_validate(item.job),
        )
        for item in recommendations
    ]


@router.get("/jobs/export", response_model=list[ExportedJob])
def get_export_preview(
    platform: str | None = Query(default="all"),
    current_user: User = Depends(get_current_user),
):
    _ = current_user
    items = _filter_by_platform(read_exported_jobs(), platform)
    return [ExportedJob(**job) for job in items]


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

    if not _is_linkedin_job(job) and not _is_easy_apply_candidate(job):
        task = create_task(db, current_user.id, "manual_apply", f"Manual application required for {job.title}.")
        application = (
            db.query(Application)
            .filter(Application.user_id == current_user.id, Application.job_id == job.id)
            .order_by(Application.timestamp.desc())
            .first()
        )
        if application is None:
            application = Application(
                user_id=current_user.id,
                job_id=job.id,
                status="Manual Required",
                notes=job.manual_reason or "This job requires manual application steps.",
            )
        else:
            application.status = "Manual Required"
            application.notes = job.manual_reason or "This job requires manual application steps."

        job.status = "Manual Required"
        job.last_error = job.manual_reason or "This job requires manual application steps."
        db.add_all([job, application])
        db.commit()
        trigger_uipath_async(
            current_user.id,
            {"title": job.title, "company": job.company, "link": job.link},
            reason=job.last_error,
            task_id=task.id,
        )

        updated_task = update_task(db, task.id, "completed", "Manual application required. Open the job link to continue.")
        record_log(db, current_user.id, f"Manual apply required: {job.title}.", task_id=task.id)
        return QueuedActionResponse(
            task=TaskRead.model_validate(updated_task or task),
            message="This job requires manual application steps.",
        )

    task = create_task(db, current_user.id, "apply", f"Queued application for {job.title}.")
    record_log(db, current_user.id, f"Application queued for {job.title}.", task_id=task.id)
    _launch_worker(run_apply_task, current_user.id, job.id, task.id)
    return QueuedActionResponse(task=TaskRead.model_validate(task), message="Application task started.")


@router.post("/auto-apply")
def auto_apply_job(
    payload: ApplyJobRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    job = _user_job_query(db, current_user.id).filter(Job.id == payload.job_id).first()
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")

    if not _is_linkedin_job(job) and not _is_easy_apply_candidate(job):
        job.status = "Manual Required"
        job.last_error = job.manual_reason or "This job requires manual application steps."
        db.add(job)
        db.commit()
        trigger_uipath_async(
            current_user.id,
            {"title": job.title, "company": job.company, "link": job.link},
            reason=job.last_error,
        )
        return {
            "status": "Manual Required",
            "redirect_url": job.link,
            "reason": job.last_error,
        }

    task = create_task(db, current_user.id, "auto_apply", f"Queued auto apply for {job.title}.")
    record_log(db, current_user.id, f"Auto apply queued for {job.title}.", task_id=task.id)
    _launch_worker(run_apply_task, current_user.id, job.id, task.id)
    return {
        "status": "Queued",
        "task_id": task.id,
        "message": "Auto apply started.",
        "redirect_url": None,
    }


@router.post("/email/scan", response_model=QueuedActionResponse)
def queue_email_scan(
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    task = create_task(db, current_user.id, "email_scan", "Queued LinkedIn email scan.")
    record_log(db, current_user.id, "Email scan queued.", level="INFO", task_id=task.id)
    _launch_worker(run_email_scan_task, current_user.id, task.id)
    return QueuedActionResponse(task=TaskRead.model_validate(task), message="Email scan started.")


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
    _launch_worker(run_resume_apply_task, current_user.id, application.id, task.id)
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
    _launch_worker(run_apply_task, current_user.id, application.job_id, task.id)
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
        .limit(5)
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
        easy_apply_jobs=sum(1 for job in jobs if job.category == "Easy Apply"),
        manual_apply_jobs=sum(1 for job in jobs if job.category == "Manual Apply"),
        applied=sum(1 for job in jobs if job.status == "Applied"),
        pending=sum(1 for job in jobs if job.status == "Pending"),
        skipped=sum(1 for job in jobs if job.status == "Skipped"),
        failed=sum(1 for job in jobs if job.status == "Failed"),
        manual_required=sum(1 for job in jobs if job.status in {"Manual Apply Required", "Manual Required"}),
        in_review=sum(1 for job in jobs if job.status == "In Review"),
        rejected=sum(1 for job in jobs if job.status == "Rejected"),
        interview=sum(1 for job in jobs if job.status == "Interview"),
        offer=sum(1 for job in jobs if job.status == "Offer"),
        bookmarked=sum(1 for job in jobs if job.bookmarked),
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
        if application.status in grouped[label]:
            grouped[label][application.status] += 1
        elif application.status == "Applied":
            grouped[label]["Applied"] += 1
        elif application.status == "Rejected":
            grouped[label]["Rejected"] += 1
        elif application.status == "Interview":
            grouped[label]["Interview"] += 1
        elif application.status == "Offer":
            grouped[label]["Offer"] += 1
        else:
            grouped[label]["In Review"] += 1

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
    limit: int = Query(default=5, ge=1, le=50),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    logs = (
        db.query(AutomationLog)
        .filter(AutomationLog.user_id == current_user.id)
        .order_by(AutomationLog.created_at.desc())
        .limit(limit)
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


@router.post("/logs/clear")
def clear_logs(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    db.query(AutomationLog).filter(AutomationLog.user_id == current_user.id).delete()
    db.commit()
    return {"message": "Logs cleared"}


@router.post("/worker/logs/clear")
def clear_worker_logs(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    db.query(AutomationTask).filter(AutomationTask.user_id == current_user.id).delete()
    db.commit()
    return {"message": "Worker logs cleared"}


@router.get("/jobs/export/preview", response_model=ExportPreviewResponse)
def get_export_file_preview(
    current_user: User = Depends(get_current_user),
):
    _ = current_user
    return ExportPreviewResponse(**read_export_preview())
