from sqlalchemy import create_engine, text
from sqlalchemy.orm import declarative_base, sessionmaker

from .config import settings


settings.ensure_directories()

connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, connect_args=connect_args, future=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)
Base = declarative_base()


SQLITE_MIGRATIONS = {
    "jobs": {
        "category": "ALTER TABLE jobs ADD COLUMN category VARCHAR(50) NOT NULL DEFAULT 'Manual Apply'",
        "location": "ALTER TABLE jobs ADD COLUMN location VARCHAR(255)",
        "platform": "ALTER TABLE jobs ADD COLUMN platform VARCHAR(100) NOT NULL DEFAULT 'LinkedIn'",
        "posted_at": "ALTER TABLE jobs ADD COLUMN posted_at DATETIME",
        "posted_ts": "ALTER TABLE jobs ADD COLUMN posted_ts INTEGER",
        "posted_label": "ALTER TABLE jobs ADD COLUMN posted_label VARCHAR(100)",
        "relevance_score": "ALTER TABLE jobs ADD COLUMN relevance_score FLOAT",
        "match_percentage": "ALTER TABLE jobs ADD COLUMN match_percentage INTEGER",
        "apply_mode": "ALTER TABLE jobs ADD COLUMN apply_mode VARCHAR(50) NOT NULL DEFAULT 'manual'",
        "manual_reason": "ALTER TABLE jobs ADD COLUMN manual_reason TEXT",
    },
    "user_profiles": {
        "degree": "ALTER TABLE user_profiles ADD COLUMN degree VARCHAR(255)",
        "university": "ALTER TABLE user_profiles ADD COLUMN university VARCHAR(255)",
        "graduation_year": "ALTER TABLE user_profiles ADD COLUMN graduation_year VARCHAR(20)",
        "current_role": "ALTER TABLE user_profiles ADD COLUMN current_role VARCHAR(255)",
        "current_company": "ALTER TABLE user_profiles ADD COLUMN current_company VARCHAR(255)",
        "experience_duration": "ALTER TABLE user_profiles ADD COLUMN experience_duration VARCHAR(100)",
        "email_scan_address": "ALTER TABLE user_profiles ADD COLUMN email_scan_address VARCHAR(255)",
        "email_scan_password_encrypted": "ALTER TABLE user_profiles ADD COLUMN email_scan_password_encrypted TEXT",
        "email_scan_enabled": "ALTER TABLE user_profiles ADD COLUMN email_scan_enabled BOOLEAN NOT NULL DEFAULT 0",
        "email_scan_auto": "ALTER TABLE user_profiles ADD COLUMN email_scan_auto BOOLEAN NOT NULL DEFAULT 0",
        "email_scan_last_scanned_at": "ALTER TABLE user_profiles ADD COLUMN email_scan_last_scanned_at DATETIME",
        "resume_top_skills_json": "ALTER TABLE user_profiles ADD COLUMN resume_top_skills_json TEXT",
        "resume_top_roles_json": "ALTER TABLE user_profiles ADD COLUMN resume_top_roles_json TEXT",
        "resume_keyword_frequency_json": "ALTER TABLE user_profiles ADD COLUMN resume_keyword_frequency_json TEXT",
        "suggested_search_query": "ALTER TABLE user_profiles ADD COLUMN suggested_search_query VARCHAR(255)",
        "resume_last_analyzed_at": "ALTER TABLE user_profiles ADD COLUMN resume_last_analyzed_at DATETIME",
    },
}


def _sqlite_table_columns(connection, table_name: str) -> set[str]:
    rows = connection.execute(text(f"PRAGMA table_info({table_name})")).mappings().all()
    return {row["name"] for row in rows}


def run_migrations() -> None:
    if not settings.database_url.startswith("sqlite"):
        return

    with engine.begin() as connection:
        for table_name, migrations in SQLITE_MIGRATIONS.items():
            existing_columns = _sqlite_table_columns(connection, table_name)
            if not existing_columns:
                continue

            for column_name, statement in migrations.items():
                if column_name not in existing_columns:
                    connection.execute(text(statement))


def init_db() -> None:
    from . import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    run_migrations()
