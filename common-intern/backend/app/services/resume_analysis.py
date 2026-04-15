from __future__ import annotations

import json
import re
import subprocess
from collections import Counter
from datetime import datetime
from pathlib import Path

from ..config import settings


TOKEN_PATTERN = re.compile(r"[a-zA-Z][a-zA-Z0-9+#.\-]{1,}")
STOPWORDS = {
    "about",
    "after",
    "also",
    "and",
    "application",
    "build",
    "built",
    "company",
    "create",
    "data",
    "for",
    "from",
    "have",
    "into",
    "job",
    "jobs",
    "like",
    "more",
    "role",
    "roles",
    "that",
    "the",
    "their",
    "there",
    "they",
    "this",
    "using",
    "with",
    "work",
}
SKILL_KEYWORDS = [
    "python",
    "java",
    "javascript",
    "typescript",
    "react",
    "node",
    "fastapi",
    "django",
    "flask",
    "sql",
    "postgresql",
    "mysql",
    "mongodb",
    "docker",
    "kubernetes",
    "aws",
    "azure",
    "gcp",
    "redis",
    "linux",
    "selenium",
    "machine",
    "learning",
    "nlp",
    "data",
    "analysis",
    "backend",
    "frontend",
    "api",
    "git",
]
ROLE_KEYWORDS = [
    "software engineer",
    "backend engineer",
    "frontend engineer",
    "full stack engineer",
    "python developer",
    "backend developer",
    "web developer",
    "machine learning engineer",
    "data engineer",
    "data analyst",
    "devops engineer",
    "qa engineer",
    "automation engineer",
    "intern",
]


def _tokenize(text: str) -> list[str]:
    return [token.lower() for token in TOKEN_PATTERN.findall(text or "")]


def _load_pdf_text(resume_path: Path) -> str:
    try:
        from pypdf import PdfReader  # type: ignore
    except ImportError:
        PdfReader = None  # type: ignore[assignment]

    if PdfReader is not None:
        reader = PdfReader(str(resume_path))
        return "\n".join((page.extract_text() or "") for page in reader.pages)

    try:
        completed = subprocess.run(
            ["pdftotext", "-layout", str(resume_path), "-"],
            check=True,
            capture_output=True,
            text=True,
        )
        return completed.stdout
    except (FileNotFoundError, subprocess.CalledProcessError):
        return ""


def extract_resume_text(resume_path: str | None) -> str:
    if not resume_path:
        return ""

    path = Path(resume_path)
    if not path.exists():
        return ""

    if path.suffix.lower() == ".txt":
        return path.read_text(encoding="utf-8", errors="ignore")

    if path.suffix.lower() == ".pdf":
        return _load_pdf_text(path)

    return ""


def _top_keyword_counts(tokens: list[str], limit: int = 15) -> list[dict]:
    counts = Counter(token for token in tokens if token not in STOPWORDS and len(token) > 2)
    return [{"term": term, "count": count} for term, count in counts.most_common(limit)]


def analyze_resume(resume_path: str | None, fallback_query: str) -> dict:
    resume_text = extract_resume_text(resume_path)
    tokens = _tokenize(resume_text)
    text_blob = " ".join(tokens)

    top_skills = [skill for skill in SKILL_KEYWORDS if skill in text_blob][:8]
    top_roles = [role for role in ROLE_KEYWORDS if role in resume_text.lower()][:5]
    keyword_frequency = _top_keyword_counts(tokens)
    keywords = [item["term"] for item in keyword_frequency[:12]]

    suggested_parts = []
    suggested_parts.extend(top_roles[:2])
    suggested_parts.extend(top_skills[:4])
    suggested_parts.extend(_tokenize(fallback_query)[:3])
    if not suggested_parts:
        suggested_parts.append(fallback_query or "software engineer intern")

    suggested_search_query = " ".join(dict.fromkeys(part.strip() for part in suggested_parts if part.strip()))

    return {
        "resume_text": resume_text,
        "top_skills": top_skills,
        "top_roles": top_roles,
        "keywords": keywords,
        "keyword_frequency": keyword_frequency,
        "suggested_search_query": suggested_search_query[:255],
        "analyzed_at": datetime.utcnow(),
    }


def score_job(job_item: dict, resume_analysis: dict) -> tuple[float, dict]:
    title_text = (job_item.get("title") or "").lower()
    company_text = (job_item.get("company") or "").lower()
    description_text = (job_item.get("description") or "").lower()
    combined_text = " ".join([title_text, company_text, description_text]).strip()

    top_skills = resume_analysis.get("top_skills", [])
    top_roles = resume_analysis.get("top_roles", [])
    top_keywords = resume_analysis.get("keywords", [])

    skill_hits = [skill for skill in top_skills if skill.lower() in combined_text]
    role_hits = [role for role in top_roles if role.lower() in combined_text]
    keyword_hits = [keyword for keyword in top_keywords if keyword.lower() in combined_text]

    raw_score = (len(skill_hits) * 3) + (len(role_hits) * 4) + (len(keyword_hits) * 2)
    if combined_text and raw_score == 0:
        match_percentage = 25
    elif combined_text:
        match_percentage = min(int(raw_score * 10), 95)
    else:
        match_percentage = 0
    score = round(match_percentage / 100, 4)
    reasons = {
        "skill_hits": skill_hits,
        "role_hits": role_hits,
        "keyword_hits": keyword_hits,
        "raw_score": raw_score,
        "match_percentage": match_percentage,
    }
    return score, reasons


def build_recommendations(job_items: list[dict], resume_analysis: dict) -> tuple[list[dict], list[dict]]:
    scored_jobs = []

    for item in job_items:
        score, reasons = score_job(item, resume_analysis)
        enriched_item = {
            **item,
            "relevance_score": score,
            "match_percentage": reasons["match_percentage"],
            "feasibility": item.get("feasibility", item.get("apply_mode", "manual")),
            "score_breakdown_json": json.dumps(reasons),
        }
        scored_jobs.append(enriched_item)

    scored_jobs.sort(
        key=lambda item: (item.get("match_percentage") or 0, item.get("posted_ts") or 0),
        reverse=True,
    )

    recommended_jobs = [
        item
        for item in scored_jobs
        if (item.get("match_percentage") or 0) > int(settings.job_score_threshold * 100)
    ][: settings.max_recommendations]

    return scored_jobs, recommended_jobs
