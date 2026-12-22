
from collections.abc import Sequence

from sqlalchemy import select, func, case
from sqlalchemy.engine import RowMapping
from sqlalchemy.orm import Session

from app.models.task import Task
from app.models.user import User
from app.schemas.task import TaskCreate, TaskUpdate


class TaskRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create(self, task_data: TaskCreate) -> Task:
        task = Task(**task_data.model_dump())

        self.db.add(task)
        self.db.flush()

        return task

    def get_all(
            self,
            completed: bool | None = None,
            priority: int | None = None,
            skip: int = 0,
            limit: int = 10,
                ) -> list[Task]:
        stmt = select(Task) 
        if completed is not None:
            stmt = stmt.where(Task.completed == completed)

        if priority is not None:
            stmt = stmt.where(Task.priority == priority)

        stmt = stmt.order_by(Task.id.asc()).offset(skip).limit(limit)

        return list(self.db.scalars(stmt).all())

    def get_by_id(self, task_id: int) -> Task | None:
        return self.db.get(Task, task_id)

    def update(
        self,
        task_id: int,
        task_data: TaskUpdate
    ) -> Task | None:
        task = self.get_by_id(task_id)

        if task is None:
            return None

        updates = task_data.model_dump(exclude_unset=True)

        for field, value in updates.items():
            setattr(task, field, value)

        self.db.flush()

        return task

    def delete(self, task_id: int) -> bool:
        task = self.get_by_id(task_id)

        if task is None:
            return False

        self.db.delete(task)
        self.db.flush()

        return True

    def get_user_task_statistics(self) -> Sequence[RowMapping]:
        completed_count = func.sum(
            case((Task.completed.is_(True), 1), else_=0)
        )
        task_count = func.count(Task.id)
        stmt = (
            select(
                User.id.label("user_id"),
                User.email.label("email"),
                task_count.label("total_tasks"),
                completed_count.label("completed_tasks"),
                func.sum(
                    case((Task.completed.is_(False), 1), else_=0)
                ).label("pending_tasks"),
                case(
                    (task_count == 0, 0.0),
                    else_=100.0 * completed_count / task_count,
                ).label("completion_percentage"),
            )
            .outerjoin(Task, Task.user_id == User.id)
            .group_by(User.id, User.email)
        )
        return self.db.execute(stmt).mappings().all()
        