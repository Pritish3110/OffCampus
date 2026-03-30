import json

from ..models import User, UserProfile
from ..schemas import EducationEntry, ExperienceEntry, ProfileRead


def normalize_skills(raw_value: str | None) -> list[str]:
    if not raw_value:
        return []

    try:
        parsed = json.loads(raw_value)
        if isinstance(parsed, list):
            return [str(item).strip() for item in parsed if str(item).strip()]
    except json.JSONDecodeError:
        pass

    return [item.strip() for item in raw_value.replace("\n", ",").split(",") if item.strip()]


def normalize_education(raw_value: str | None) -> list[EducationEntry]:
    if not raw_value:
        return []

    try:
        parsed = json.loads(raw_value)
        if isinstance(parsed, list):
            return [
                EducationEntry(
                    degree=str(item.get("degree", "")),
                    university=str(item.get("university", "")),
                    gpa=str(item.get("gpa", "")),
                    graduation_year=str(item.get("graduation_year", "")),
                )
                for item in parsed
                if isinstance(item, dict)
            ]
    except json.JSONDecodeError:
        pass

    return [EducationEntry(degree=raw_value)]


def normalize_experience(raw_value: str | None) -> list[ExperienceEntry]:
    if not raw_value:
        return []

    try:
        parsed = json.loads(raw_value)
        if isinstance(parsed, list):
            return [
                ExperienceEntry(
                    role=str(item.get("role", "")),
                    company=str(item.get("company", "")),
                    duration=str(item.get("duration", "")),
                    description=str(item.get("description", "")),
                )
                for item in parsed
                if isinstance(item, dict)
            ]
    except json.JSONDecodeError:
        pass

    return [ExperienceEntry(role=raw_value, description=raw_value)]


def dump_skills(values: list[str] | None) -> str | None:
    if values is None:
        return None
    cleaned = [value.strip() for value in values if value and value.strip()]
    return json.dumps(cleaned)


def dump_education(values: list[EducationEntry] | None) -> str | None:
    if values is None:
        return None
    cleaned = [entry.model_dump() for entry in values if any(entry.model_dump().values())]
    return json.dumps(cleaned)


def dump_experience(values: list[ExperienceEntry] | None) -> str | None:
    if values is None:
        return None
    cleaned = [entry.model_dump() for entry in values if any(entry.model_dump().values())]
    return json.dumps(cleaned)


def serialize_profile(profile: UserProfile, user: User) -> ProfileRead:
    return ProfileRead(
        id=profile.id,
        user_id=profile.user_id,
        full_name=profile.full_name,
        email=user.email,
        phone_number=profile.phone_number,
        location=profile.location,
        resume_path=profile.resume_path,
        skills=normalize_skills(profile.skills),
        experience=normalize_experience(profile.experience),
        education=normalize_education(profile.education),
        preferred_title=profile.preferred_title,
        preferred_location=profile.preferred_location,
        linkedin_email=user.linkedin_email,
        gmail_email=user.gmail_email,
        email_auto_scan_enabled=profile.email_auto_scan_enabled,
        updated_at=profile.updated_at,
    )
