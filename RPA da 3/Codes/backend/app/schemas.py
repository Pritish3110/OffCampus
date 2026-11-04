from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class UserSummary(ORMModel):
    id: int
    name: str
    email: str
    linkedin_email: str


class TokenResponse(BaseModel):
    token: str
    user: UserSummary


class SignupRequest(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    email: str
    password: str = Field(min_length=8)
    linkedin_email: str
    linkedin_password: str = Field(min_length=6)


class LoginRequest(BaseModel):
    email: str
    password: str


class ProfileUpdate(BaseModel):
    email: Optional[str] = None
    full_name: Optional[str] = None
    phone_number: Optional[str] = None
    skills: Optional[str] = None
    experience: Optional[str] = None
    education: Optional[str] = None
    degree: Optional[str] = None
    university: Optional[str] = None
    graduation_year: Optional[str] = None
    current_role: Optional[str] = None
    current_company: Optional[str] = None
    experience_duration: Optional[str] = None
    preferred_title: Optional[str] = None
    preferred_location: Optional[str] = None
    linkedin_email: Optional[str] = None
    linkedin_password: Optional[str] = None
    email_scan_address: Optional[str] = None
    email_scan_password: Optional[str] = None
    email_scan_enabled: Optional[bool] = None
    email_scan_auto: Optional[bool] = None


class ProfileRead(BaseModel):
    id: int
    user_id: int
    email: str
    linkedin_email: str
    full_name: Optional[str]
    phone_number: Optional[str]
    resume_path: Optional[str]
    skills: Optional[str]
    experience: Optional[str]
    education: Optional[str]
    degree: Optional[str]
    university: Optional[str]
    graduation_year: Optional[str]
    current_role: Optional[str]
    current_company: Optional[str]
    experience_duration: Optional[str]
    preferred_title: str
    preferred_location: str
    email_scan_address: Optional[str]
    email_scan_enabled: bool
    email_scan_auto: bool
    email_scan_last_scanned_at: Optional[datetime]
    email_scan_password_set: bool
    resume_top_skills: List[str] = []
    resume_top_roles: List[str] = []
    resume_keyword_frequency: List[dict] = []
    suggested_search_query: Optional[str] = None
    resume_last_analyzed_at: Optional[datetime] = None
    updated_at: datetime


class ScrapeRequest(BaseModel):
    title: Optional[str] = None
    location: Optional[str] = None


class ExportedJob(BaseModel):
    title: str
    company: str
    location: str = ""
    category: str = "Manual Apply"
    link: str
    source: str = ""
    platform: str = ""
    posted_at: Optional[datetime] = None
    posted_ts: Optional[int] = None
    posted_label: str = ""
    status: str = "Not Applied"
    relevance_score: Optional[float] = None
    match_percentage: Optional[int] = None
    apply_mode: str = "manual"
    feasibility: str = "manual"
    manual_reason: Optional[str] = None


class JobRead(ORMModel):
    id: int
    title: str
    company: str
    location: Optional[str]
    link: str
    category: str
    source: str
    platform: str
    posted_at: Optional[datetime]
    posted_ts: Optional[int]
    posted_label: Optional[str]
    status: str
    relevance_score: Optional[float]
    match_percentage: Optional[int]
    apply_mode: str
    feasibility: Optional[str]
    manual_reason: Optional[str]
    applied_date: Optional[datetime]
    bookmarked: bool
    last_error: Optional[str]
    created_at: datetime
    updated_at: datetime


class JobListResponse(BaseModel):
    items: List[JobRead]
    total: int


class JobRecommendationRead(BaseModel):
    id: int
    user_id: int
    job_id: int
    score: float
    reasons_json: Optional[str]
    created_at: datetime
    job: JobRead


class BookmarkRequest(BaseModel):
    bookmarked: bool


class ApplyJobRequest(BaseModel):
    job_id: int


class TaskRead(ORMModel):
    id: int
    user_id: int
    task_type: str
    status: str
    detail: Optional[str]
    created_at: datetime
    updated_at: datetime


class QueuedActionResponse(BaseModel):
    task: TaskRead
    message: str


class ApplicationQuestionRead(ORMModel):
    id: int
    application_id: int
    prompt_key: str
    prompt_label: str
    prompt_type: str
    options_json: Optional[str]
    response: Optional[str]
    status: str
    created_at: datetime


class ApplicationRead(ORMModel):
    id: int
    job_id: int
    user_id: int
    status: str
    notes: Optional[str]
    timestamp: datetime


class StatusCounts(BaseModel):
    total_jobs: int
    easy_apply_jobs: int
    manual_apply_jobs: int
    applied: int
    pending: int
    skipped: int
    failed: int
    manual_required: int
    in_review: int
    rejected: int
    interview: int
    offer: int
    bookmarked: int


class StatusResponse(BaseModel):
    counts: StatusCounts
    applications: List[ApplicationRead]
    tasks: List[TaskRead]
    pending_questions: List[ApplicationQuestionRead]


class QuestionAnswer(BaseModel):
    question_id: int
    response: str


class PendingAnswersRequest(BaseModel):
    answers: List[QuestionAnswer]


class TimelinePoint(BaseModel):
    label: str
    applied: int
    in_review: int
    rejected: int
    interview: int
    offer: int


class LogRead(BaseModel):
    id: int
    user_id: int
    task_id: Optional[int]
    type: str
    message: str
    timestamp: datetime


class ExportPreviewResponse(BaseModel):
    text_path: str
    json_path: str
    raw_text: str
    items: List[dict]
