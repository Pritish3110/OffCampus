from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from ..config import settings
from ..models import UserSession
from ..security import create_session_token


def clear_expired_sessions(db: Session) -> None:
    db.query(UserSession).filter(UserSession.expires_at < datetime.utcnow()).delete()
    db.commit()


def create_session(db: Session, user_id: int) -> str:
    clear_expired_sessions(db)
    raw_token, hashed_token = create_session_token()
    session = UserSession(
        user_id=user_id,
        token_hash=hashed_token,
        expires_at=datetime.utcnow() + timedelta(hours=settings.token_ttl_hours),
    )
    db.add(session)
    db.commit()
    return raw_token

