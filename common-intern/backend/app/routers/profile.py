import json
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from ..config import settings
from ..deps import get_current_user, get_db
from ..models import User, UserProfile
from ..schemas import ProfileRead, ProfileUpdate
from ..security import encrypt_secret


router = APIRouter(tags=["profile"])


def _get_or_create_profile(db: Session, user: User) -> UserProfile:
    profile = db.query(UserProfile).filter(UserProfile.user_id == user.id).first()
    if profile:
        return profile

    profile = UserProfile(
        user_id=user.id,
        full_name=user.name,
        preferred_title="Software Engineer",
        preferred_location="India",
    )
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return profile


def _serialize_profile(profile: UserProfile, user: User) -> ProfileRead:
    def _read_json_list(raw_value: str | None):
        if not raw_value:
            return []
        try:
            parsed = json.loads(raw_value)
        except json.JSONDecodeError:
            return []
        return parsed if isinstance(parsed, list) else []

    return ProfileRead(
        id=profile.id,
        user_id=profile.user_id,
        email=user.email,
        linkedin_email=user.linkedin_email,
        full_name=profile.full_name,
        phone_number=profile.phone_number,
        resume_path=profile.resume_path,
        skills=profile.skills,
        experience=profile.experience,
        education=profile.education,
        degree=profile.degree,
        university=profile.university,
        graduation_year=profile.graduation_year,
        current_role=profile.current_role,
        current_company=profile.current_company,
        experience_duration=profile.experience_duration,
        preferred_title=profile.preferred_title,
        preferred_location=profile.preferred_location,
        email_scan_address=profile.email_scan_address,
        email_scan_enabled=profile.email_scan_enabled,
        email_scan_auto=profile.email_scan_auto,
        email_scan_last_scanned_at=profile.email_scan_last_scanned_at,
        email_scan_password_set=bool(profile.email_scan_password_encrypted),
        resume_top_skills=_read_json_list(profile.resume_top_skills_json),
        resume_top_roles=_read_json_list(profile.resume_top_roles_json),
        resume_keyword_frequency=_read_json_list(profile.resume_keyword_frequency_json),
        suggested_search_query=profile.suggested_search_query,
        resume_last_analyzed_at=profile.resume_last_analyzed_at,
        updated_at=profile.updated_at,
    )


@router.get("/profile", response_model=ProfileRead)
def get_profile(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    profile = _get_or_create_profile(db, current_user)
    return _serialize_profile(profile, current_user)


@router.put("/profile", response_model=ProfileRead)
def update_profile(
    payload: ProfileUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    profile = _get_or_create_profile(db, current_user)

    if payload.email is not None:
        normalized_email = payload.email.strip().lower()
        if not normalized_email:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email cannot be empty.")

        existing_user = (
            db.query(User)
            .filter(User.email == normalized_email, User.id != current_user.id)
            .first()
        )
        if existing_user is not None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already exists.")
        current_user.email = normalized_email

    for field in [
        "full_name",
        "phone_number",
        "skills",
        "experience",
        "education",
        "degree",
        "university",
        "graduation_year",
        "current_role",
        "current_company",
        "experience_duration",
        "preferred_title",
        "preferred_location",
        "email_scan_enabled",
        "email_scan_auto",
    ]:
        value = getattr(payload, field)
        if value is not None:
            setattr(profile, field, value)

    if payload.full_name is not None and payload.full_name.strip():
        current_user.name = payload.full_name.strip()

    if payload.linkedin_email:
        current_user.linkedin_email = payload.linkedin_email
    if payload.linkedin_password:
        current_user.linkedin_password_encrypted = encrypt_secret(payload.linkedin_password)
    if payload.email_scan_address is not None:
        cleaned_address = payload.email_scan_address.strip().lower()
        profile.email_scan_address = cleaned_address or None
    if payload.email_scan_password:
        profile.email_scan_password_encrypted = encrypt_secret(payload.email_scan_password)
    if profile.email_scan_enabled is False:
        profile.email_scan_auto = False

    db.add_all([profile, current_user])
    db.commit()
    db.refresh(profile)
    db.refresh(current_user)
    return _serialize_profile(profile, current_user)


@router.post("/profile/resume", response_model=ProfileRead)
def upload_resume(
    resume: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if not resume.filename:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Resume file is required.")

    profile = _get_or_create_profile(db, current_user)
    safe_name = Path(resume.filename).name.replace(" ", "_")
    output_path = settings.uploads_dir / f"user_{current_user.id}_{safe_name}"
    output_path.write_bytes(resume.file.read())

    profile.resume_path = str(output_path)
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return _serialize_profile(profile, current_user)
