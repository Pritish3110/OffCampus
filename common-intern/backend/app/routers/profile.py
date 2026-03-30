from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from ..config import settings
from ..deps import get_current_user, get_db
from ..models import User, UserProfile
from ..schemas import ProfileRead, ProfileUpdate
from ..security import encrypt_secret
from ..services.profile_service import (
    dump_education,
    dump_experience,
    dump_skills,
    serialize_profile,
)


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
        email_auto_scan_enabled=False,
    )
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return profile


@router.get("/profile", response_model=ProfileRead)
def get_profile(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    profile = _get_or_create_profile(db, current_user)
    return serialize_profile(profile, current_user)


@router.put("/profile", response_model=ProfileRead)
def update_profile(
    payload: ProfileUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    profile = _get_or_create_profile(db, current_user)

    simple_profile_fields = [
        "full_name",
        "phone_number",
        "location",
        "preferred_title",
        "preferred_location",
    ]
    for field in simple_profile_fields:
        value = getattr(payload, field)
        if value is not None:
            setattr(profile, field, value)

    skills_json = dump_skills(payload.skills)
    if skills_json is not None:
        profile.skills = skills_json

    education_json = dump_education(payload.education)
    if education_json is not None:
        profile.education = education_json

    experience_json = dump_experience(payload.experience)
    if experience_json is not None:
        profile.experience = experience_json

    if payload.email_auto_scan_enabled is not None:
        profile.email_auto_scan_enabled = payload.email_auto_scan_enabled

    if payload.linkedin_email is not None and payload.linkedin_email.strip():
        current_user.linkedin_email = payload.linkedin_email.strip()
    if payload.linkedin_password is not None and payload.linkedin_password.strip():
        current_user.linkedin_password_encrypted = encrypt_secret(payload.linkedin_password.strip())
    if payload.gmail_email is not None:
        current_user.gmail_email = payload.gmail_email.strip() or None
    if payload.gmail_password is not None and payload.gmail_password.strip():
        current_user.gmail_password_encrypted = encrypt_secret(payload.gmail_password.strip())

    db.add_all([profile, current_user])
    db.commit()
    db.refresh(profile)
    db.refresh(current_user)
    return serialize_profile(profile, current_user)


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
    return serialize_profile(profile, current_user)
