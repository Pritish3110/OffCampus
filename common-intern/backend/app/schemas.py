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


class EducationEntry(BaseModel):
    degree: str = ""
    university: str = ""
    gpa: str = ""
    graduation_year: str = ""


class ExperienceEntry(BaseModel):
    role: str = ""
    company: str = ""
    duration: str = ""
    description: str = ""


class ProfileUpdate(BaseModel):
    full_name: Optional[str] = None
    phone_number: Optional[str] = None
    location: Optional[str] = None
    skills: Optional[list[str]] = None
    experience: Optional[list[ExperienceEntry]] = None
    education: Optional[list[EducationEntry]] = None
    preferred_title: Optional[str] = None
    preferred_location: Optional[str] = None
    linkedin_email: Optional[str] = None
    linkedin_password: Optional[str] = None
    gmail_email: Optional[str] = None
    gmail_password: Optional[str] = None
    email_auto_scan_enabled: Optional[bool] = None


class ProfileRead(BaseModel):
    id: int
    user_id: int
    full_name: Optional[str]
    email: str
    phone_number: Optional[str]
    location: Optional[str]
    resume_path: Optional[str]
    skills: list[str]
    experience: list[ExperienceEntry]
    education: list[EducationEntry]
    preferred_title: str
    preferred_location: str
    linkedin_email: str
    gmail_email: Optional[str]
    email_auto_scan_enabled: bool
    updated_at: datetime


class ScrapeRequest(BaseModel):
    title: Optional[str] = None
    location: Optional[str] = None


class ExportedJob(BaseModel):
    title: str
    company: str
    link: str


class JobRead(ORMModel):
    id: int
    title: str
    company: str
    link: str
    source: str
    status: str
    applied_date: Optional[datetime]
    bookmarked: bool
    last_error: Optional[str]
    created_at: datetime
    updated_at: datetime


class JobListResponse(BaseModel):
    items: List[JobRead]
    total: int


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
    applied: int
    pending: int
    skipped: int
    failed: int
    bookmarked: int
    manual_required: int
    in_review: int
    rejected: int
    interview: int
    offer: int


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


class EmailScanUpdate(BaseModel):
    title: str
    company: str
    status: str
    subject: str
    timestamp: Optional[str] = None


class EmailScanResponse(BaseModel):
    message: str
    updates: int
    items: List[EmailScanUpdate]
