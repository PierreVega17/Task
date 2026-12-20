from typing import Any

from sqlalchemy.orm import Session

from app.models.task_history import TaskHistory


class HistoryRepository:

    def __init__(self, db: Session) -> None:
        self.db = db

    def create(
        self,
        task_id: int,
        action: str,
        details: dict[str, Any] | None = None
    ) -> TaskHistory:
        history = TaskHistory(
            task_id=task_id,
            action=action,
            details=details if details is not None else {}
        )

        self.db.add(history)
        self.db.flush()

        return history