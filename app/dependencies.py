from fastapi import Depends
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.repositories.task_repository import TaskRepository
from app.services.task_service import TaskService
from app.unit_of_work.sqlalchemy_unit_of_work import SQLAlchemyUnitOfWork


def get_task_repository(
    db: Session = Depends(get_db),
) -> TaskRepository:
    return TaskRepository(db)


def get_task_service(
    db: Session = Depends(get_db),
) -> TaskService:
    return TaskService(SQLAlchemyUnitOfWork(db))
