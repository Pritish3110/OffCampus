from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import relationship

from .database import Base


def utcnow() -> datetime:
    return datetime.utcnow()


class TimestampMixin:
    created_at = Column(DateTime, default=utcnow, nullable=False)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)


class User(TimestampMixin, Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    email = Column(String(255), unique=True, index=True, nullable=False)
    password_hash = Column(String(512), nullable=False)
    linkedin_email = Column(String(255), nullable=False)
    linkedin_password_encrypted = Column(Text, nullable=False)

    profile = relationship("UserProfile", back_populates="user", uselist=False, cascade="all, delete-orphan")
    jobs = relationship("Job", back_populates="user", cascade="all, delete-orphan")
    applications = relationship("Application", back_populates="user", cascade="all, delete-orphan")
    sessions = relationship("UserSession", back_populates="user", cascade="all, delete-orphan")
    tasks = relationship("AutomationTask", back_populates="user", cascade="all, delete-orphan")
    logs = relationship("AutomationLog", back_populates="user", cascade="all, delete-orphan")
    recommendations = relationship("JobRecommendation", back_populates="user", cascade="all, delete-orphan")


class UserProfile(TimestampMixin, Base):
    __tablename__ = "user_profiles"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False)
    full_name = Column(String(255), nullable=True)
    phone_number = Column(String(50), nullable=True)
    resume_path = Column(Text, nullable=True)
    skills = Column(Text, nullable=True)
    experience = Column(Text, nullable=True)
    education = Column(Text, nullable=True)
    degree = Column(String(255), nullable=True)
    university = Column(String(255), nullable=True)
    graduation_year = Column(String(20), nullable=True)
    current_role = Column(String(255), nullable=True)
    current_company = Column(String(255), nullable=True)
    experience_duration = Column(String(100), nullable=True)
    preferred_title = Column(String(255), default="Software Engineer", nullable=False)
    preferred_location = Column(String(255), default="India", nullable=False)
    email_scan_address = Column(String(255), nullable=True)
    email_scan_password_encrypted = Column(Text, nullable=True)
    email_scan_enabled = Column(Boolean, default=False, nullable=False)
    email_scan_auto = Column(Boolean, default=False, nullable=False)
    email_scan_last_scanned_at = Column(DateTime, nullable=True)
    resume_top_skills_json = Column(Text, nullable=True)
    resume_top_roles_json = Column(Text, nullable=True)
    resume_keyword_frequency_json = Column(Text, nullable=True)
    suggested_search_query = Column(String(255), nullable=True)
    resume_last_analyzed_at = Column(DateTime, nullable=True)

    user = relationship("User", back_populates="profile")


class Job(TimestampMixin, Base):
    __tablename__ = "jobs"
    __table_args__ = (UniqueConstraint("user_id", "link", name="uq_user_job_link"),)

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    company = Column(String(255), nullable=False)
    location = Column(String(255), nullable=True)
    link = Column(Text, nullable=False)
    category = Column(String(50), default="Manual Apply", nullable=False)
    source = Column(String(50), default="LinkedIn", nullable=False)
    platform = Column(String(100), default="LinkedIn", nullable=False)
    posted_at = Column(DateTime, nullable=True)
    posted_ts = Column(Integer, nullable=True, index=True)
    posted_label = Column(String(100), nullable=True)
    status = Column(String(50), default="Not Applied", nullable=False)
    relevance_score = Column(Float, nullable=True)
    match_percentage = Column(Integer, nullable=True)
    apply_mode = Column(String(50), default="manual", nullable=False)
    manual_reason = Column(Text, nullable=True)
    applied_date = Column(DateTime, nullable=True)
    bookmarked = Column(Boolean, default=False, nullable=False)
    last_error = Column(Text, nullable=True)

    user = relationship("User", back_populates="jobs")
    applications = relationship("Application", back_populates="job", cascade="all, delete-orphan")
    recommendations = relationship("JobRecommendation", back_populates="job", cascade="all, delete-orphan")

    @property
    def feasibility(self) -> str:
        return self.apply_mode or "manual"


class Application(Base):
    __tablename__ = "applications"

    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(Integer, ForeignKey("jobs.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    status = Column(String(50), nullable=False)
    notes = Column(Text, nullable=True)
    timestamp = Column(DateTime, default=utcnow, nullable=False)

    job = relationship("Job", back_populates="applications")
    user = relationship("User", back_populates="applications")
    questions = relationship("ApplicationQuestion", back_populates="application", cascade="all, delete-orphan")


class ApplicationQuestion(Base):
    __tablename__ = "application_questions"

    id = Column(Integer, primary_key=True, index=True)
    application_id = Column(Integer, ForeignKey("applications.id"), nullable=False, index=True)
    prompt_key = Column(String(255), nullable=False)
    prompt_label = Column(Text, nullable=False)
    prompt_type = Column(String(50), default="text", nullable=False)
    options_json = Column(Text, nullable=True)
    response = Column(Text, nullable=True)
    status = Column(String(50), default="pending", nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    application = relationship("Application", back_populates="questions")


class AutomationTask(TimestampMixin, Base):
    __tablename__ = "automation_tasks"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    task_type = Column(String(50), nullable=False)
    status = Column(String(50), default="queued", nullable=False)
    detail = Column(Text, nullable=True)

    user = relationship("User", back_populates="tasks")
    logs = relationship("AutomationLog", back_populates="task")


class AutomationLog(Base):
    __tablename__ = "automation_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    task_id = Column(Integer, ForeignKey("automation_tasks.id"), nullable=True, index=True)
    level = Column(String(20), default="info", nullable=False)
    message = Column(Text, nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    user = relationship("User", back_populates="logs")
    task = relationship("AutomationTask", back_populates="logs")


class JobRecommendation(Base):
    __tablename__ = "job_recommendations"
    __table_args__ = (UniqueConstraint("user_id", "job_id", name="uq_user_job_recommendation"),)

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    job_id = Column(Integer, ForeignKey("jobs.id"), nullable=False, index=True)
    score = Column(Float, nullable=False)
    reasons_json = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    user = relationship("User", back_populates="recommendations")
    job = relationship("Job", back_populates="recommendations")


class UserSession(Base):
    __tablename__ = "user_sessions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    token_hash = Column(String(128), unique=True, nullable=False, index=True)
    expires_at = Column(DateTime, nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    user = relationship("User", back_populates="sessions")
