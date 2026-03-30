import os
from dataclasses import dataclass
from pathlib import Path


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
    gmail_imap_host: str = os.getenv("GMAIL_IMAP_HOST", "imap.gmail.com")
    gmail_imap_port: int = int(os.getenv("GMAIL_IMAP_PORT", "993"))
    email_scan_message_limit: int = int(os.getenv("EMAIL_SCAN_MESSAGE_LIMIT", "80"))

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
