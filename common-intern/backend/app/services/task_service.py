from datetime import datetime

from sqlalchemy.orm import Session

from ..models import AutomationTask


def create_task(db: Session, user_id: int, task_type: str, detail: str) -> AutomationTask:
    task = AutomationTask(user_id=user_id, task_type=task_type, status="queued", detail=detail)
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


def update_task(db: Session, task_id: int, status: str, detail: str | None = None) -> AutomationTask | None:
    task = db.query(AutomationTask).filter(AutomationTask.id == task_id).first()
    if task is None:
        return None

    task.status = status
    if detail is not None:
        task.detail = detail
    task.updated_at = datetime.utcnow()
    db.add(task)
    db.commit()
    db.refresh(task)
    return task

