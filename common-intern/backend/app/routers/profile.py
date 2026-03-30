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


@router.get("/profile", response_model=ProfileRead)
def get_profile(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    profile = _get_or_create_profile(db, current_user)
    return ProfileRead.model_validate(profile)


@router.put("/profile", response_model=ProfileRead)
def update_profile(
    payload: ProfileUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    profile = _get_or_create_profile(db, current_user)

    for field in [
        "full_name",
        "phone_number",
        "skills",
        "experience",
        "education",
        "preferred_title",
        "preferred_location",
    ]:
        value = getattr(payload, field)
        if value is not None:
            setattr(profile, field, value)

    if payload.linkedin_email:
        current_user.linkedin_email = payload.linkedin_email
    if payload.linkedin_password:
        current_user.linkedin_password_encrypted = encrypt_secret(payload.linkedin_password)

    db.add_all([profile, current_user])
    db.commit()
    db.refresh(profile)
    return ProfileRead.model_validate(profile)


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
    return ProfileRead.model_validate(profile)

