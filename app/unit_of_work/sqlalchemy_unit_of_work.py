from sqlalchemy.orm import Session

from app.repositories.task_repository import TaskRepository
from app.repositories.history_repository import HistoryRepository

class SQLAlchemyUnitOfWork:

    def __init__(self, db: Session) -> None:
        self.db = db
        self.tasks = TaskRepository(db)
        self.history = HistoryRepository(db)
        self._committed = False

    def __enter__(self):
        self._committed = False
        return self

    def commit(self) -> None:
        self.db.commit()
        self._committed = True

    def rollback(self) -> None:
        self.db.rollback()

    def __exit__(self, exc_type, exc_value, traceback):
        try:
            self.db.expunge_all()

            if exc_type is not None:
                self.rollback()
            elif not self._committed:
                self.rollback()
        finally:
            self.db.close()