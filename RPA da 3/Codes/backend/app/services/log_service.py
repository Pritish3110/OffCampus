import json
from datetime import datetime

from sqlalchemy.orm import Session

from ..models import AutomationLog


def record_log(db: Session, user_id: int, message: str, level: str = "INFO", task_id: int | None = None) -> None:
    normalized_level = level.upper()
    db.add(
        AutomationLog(
            user_id=user_id,
            task_id=task_id,
            level=normalized_level,
            message=message,
        )
    )
    db.commit()
    print(
        json.dumps(
            {
                "type": normalized_level,
                "message": message,
                "timestamp": datetime.utcnow().isoformat(),
            }
        )
    )
