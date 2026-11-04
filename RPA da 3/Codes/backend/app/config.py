import os
from dataclasses import dataclass
from pathlib import Path


def _env_bool(name: str, default: str = "0") -> bool:
    return os.getenv(name, default).strip().lower() in {"1", "true", "yes", "on"}


@dataclass
class Settings:
    app_name: str = "Internship & Job Automation Platform"
    frontend_url: str = os.getenv("FRONTEND_URL", "http://localhost:5173")
    secret_key: str = os.getenv("APP_SECRET_KEY", "change-me-in-production")
    fernet_key: str = os.getenv("FERNET_KEY", "")
    token_ttl_hours: int = int(os.getenv("TOKEN_TTL_HOURS", "168"))
    linkedin_rate_limit_seconds: float = float(os.getenv("LINKEDIN_RATE_LIMIT_SECONDS", "2.2"))
    selenium_retry_attempts: int = int(os.getenv("SELENIUM_RETRY_ATTEMPTS", "3"))
    selenium_timeout_seconds: int = int(os.getenv("SELENIUM_TIMEOUT_SECONDS", "30"))
    job_recency_days: int = int(os.getenv("JOB_RECENCY_DAYS", "7"))
    job_score_threshold: float = float(os.getenv("JOB_SCORE_THRESHOLD", "0.4"))
    max_recommendations: int = int(os.getenv("MAX_RECOMMENDATIONS", "40"))
    enable_unstable_sources: bool = _env_bool("ENABLE_UNSTABLE_SOURCES", "0")
    enable_indeed_source: bool = _env_bool("ENABLE_INDEED_SOURCE", "0")
    enable_glassdoor_source: bool = _env_bool("ENABLE_GLASSDOOR_SOURCE", "0")
    enable_wellfound_source: bool = _env_bool("ENABLE_WELLFOUND_SOURCE", "0")
    uipath_api_url: str = os.getenv("UIPATH_API_URL", "").strip()
    uipath_api_token: str = os.getenv("UIPATH_API_TOKEN", "").strip()
    uipath_request_timeout_seconds: int = int(os.getenv("UIPATH_REQUEST_TIMEOUT_SECONDS", "8"))

    @property
    def project_root(self) -> Path:
        return Path(__file__).resolve().parents[2]

    @property
    def backend_root(self) -> Path:
        return Path(__file__).resolve().parents[1]

    @property
    def storage_dir(self) -> Path:
        return self.backend_root / "storage"

    @property
    def uploads_dir(self) -> Path:
        return self.storage_dir / "uploads"

    @property
    def database_path(self) -> Path:
        return self.storage_dir / "app.db"

    @property
    def database_url(self) -> str:
        return os.getenv("DATABASE_URL", f"sqlite:///{self.database_path}")

    @property
    def job_links_text_file(self) -> Path:
        return self.project_root / "job_links.txt"

    @property
    def job_links_json_file(self) -> Path:
        return self.project_root / "job_links.json"

    def ensure_directories(self) -> None:
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.uploads_dir.mkdir(parents=True, exist_ok=True)


settings = Settings()
