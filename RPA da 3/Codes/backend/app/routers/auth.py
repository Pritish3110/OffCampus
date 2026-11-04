from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..deps import get_current_user, get_db
from ..models import User, UserProfile
from ..schemas import LoginRequest, SignupRequest, TokenResponse, UserSummary
from ..security import encrypt_secret, hash_password, verify_password
from ..services.auth_service import create_session


router = APIRouter(tags=["auth"])


@router.post("/signup", response_model=TokenResponse)
def signup(payload: SignupRequest, db: Session = Depends(get_db)):
    existing_user = db.query(User).filter(User.email == payload.email.lower()).first()
    if existing_user:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already exists.")

    user = User(
        name=payload.name,
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
        linkedin_email=payload.linkedin_email,
        linkedin_password_encrypted=encrypt_secret(payload.linkedin_password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    profile = UserProfile(
        user_id=user.id,
        full_name=payload.name,
        preferred_title="Software Engineer",
        preferred_location="India",
    )
    db.add(profile)
    db.commit()

    token = create_session(db, user.id)
    return TokenResponse(token=token, user=UserSummary.model_validate(user))


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")

    token = create_session(db, user.id)
    return TokenResponse(token=token, user=UserSummary.model_validate(user))


@router.get("/me", response_model=UserSummary)
def me(current_user: User = Depends(get_current_user)):
    return UserSummary.model_validate(current_user)

