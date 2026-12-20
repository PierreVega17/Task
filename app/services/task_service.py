
from app.schemas.task import TaskCreate, TaskUpdate
from app.models.task import Task
from app.exceptions.task_exceptions import TaskNotFoundError
from app.unit_of_work.sqlalchemy_unit_of_work import SQLAlchemyUnitOfWork


class TaskService:
    def __init__(self, uow: SQLAlchemyUnitOfWork) -> None:
        self.uow = uow

    def create_task(self, task_data: TaskCreate) -> Task:
        with self.uow as uow:
            task = uow.tasks.create(task_data)

            uow.history.create(
                task_id=task.id,
                action="created",
                details={"title": task.title}
            )       

            uow.commit()
            return task

    def get_tasks(
            self,
            completed: bool | None = None,
            priority: int | None = None,
            skip: int = 0,
            limit: int = 10
            ) -> list[Task]:
        
        with self.uow as uow:
            return uow.tasks.get_all(
                completed=completed,
                priority=priority,
                skip=skip,
                limit=limit
            )

    def get_task(self, task_id: int) -> Task:
        with self.uow as uow:
            task = uow.tasks.get_by_id(task_id)

            if task is None:
                raise TaskNotFoundError("Task not found")

            return task

    def update_task(
        self,
        task_id: int,
        task_data: TaskUpdate
    ) -> Task:
        with self.uow as uow:
            task = uow.tasks.update(task_id, task_data)

            if task is None:
                raise TaskNotFoundError("Task not found")
            uow.commit()

            return task

    def delete_task(self, task_id: int) -> None:
        with self.uow as uow:
            deleted = uow.tasks.delete(task_id)

            if not deleted:
                raise TaskNotFoundError("Task not found")
            uow.commit()
