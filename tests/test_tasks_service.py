import pytest
from unittest.mock import MagicMock
from sqlalchemy.exc import SQLAlchemyError

from app.exceptions.task_exceptions import TaskNotFoundError
from app.models.task import Task
from app.repositories.history_repository import HistoryRepository
from app.repositories.task_repository import TaskRepository
from app.schemas.task import TaskCreate, TaskUpdate
from app.services.task_service import TaskService
from app.unit_of_work.sqlalchemy_unit_of_work import SQLAlchemyUnitOfWork


def make_service():
    uow = MagicMock(spec=SQLAlchemyUnitOfWork)
    uow.__enter__.return_value = uow
    uow.tasks = MagicMock(spec=TaskRepository)  
    uow.history = MagicMock(spec=HistoryRepository)

    service = TaskService(uow)
    return uow, service


def make_task():
    return Task(
        id=1,
        title="Task 1",
        description="Description 1",
        completed=False,
        priority=1,
    )


def test_create_task_success():
    uow, service = make_service()
    task_data: TaskCreate = TaskCreate.model_validate({
        "title": "Task 1",
        "description": "Description 1",
    })
    uow.tasks.create.return_value = make_task()

    task = service.create_task(task_data)

    assert isinstance(task, Task)
    assert task.title == "Task 1"
    uow.tasks.create.assert_called_once_with(task_data)
    uow.history.create.assert_called_once_with(
        task_id=1,
        action="created",
        details={"title": "Task 1"},
    )
    uow.commit.assert_called_once_with()


def test_get_tasks():
    uow, service = make_service()
    task = make_task()
    uow.tasks.get_all.return_value = [task]

    tasks = service.get_tasks()

    assert tasks == [task]
    uow.tasks.get_all.assert_called_once_with(
        completed=None,
        priority=None,
        skip=0,
        limit=10,
    )
    uow.commit.assert_not_called()


def test_get_tasks_with_filters():
    uow, service = make_service()
    tasks = [make_task()]
    uow.tasks.get_all.return_value = tasks

    result = service.get_tasks(
        completed=False,
        priority=3,
        skip=2,
        limit=5,
    )

    assert result == tasks
    uow.tasks.get_all.assert_called_once_with(
        completed=False,
        priority=3,
        skip=2,
        limit=5,
    )
    uow.commit.assert_not_called()


def test_get_task_success():
    uow, service = make_service()
    uow.tasks.get_by_id.return_value = make_task()

    task = service.get_task(1)

    assert isinstance(task, Task)
    assert task.id == 1
    uow.tasks.get_by_id.assert_called_once_with(1)


def test_get_task_not_found():
    uow, service = make_service()
    uow.tasks.get_by_id.return_value = None

    with pytest.raises(TaskNotFoundError, match="Task not found"):
        service.get_task(999)


def test_delete_task_success():
    uow, service = make_service()
    uow.tasks.delete.return_value = True

    service.delete_task(1)

    uow.tasks.delete.assert_called_once_with(1)
    uow.commit.assert_called_once_with()


def test_delete_task_not_found():
    uow, service = make_service()
    uow.tasks.delete.return_value = False

    with pytest.raises(TaskNotFoundError, match="Task not found"):
        service.delete_task(999)

    uow.commit.assert_not_called()


def test_update_task_success():
    uow, service = make_service()
    task_data = TaskUpdate(title="Updated Task")
    updated_task = Task(
        id=1,
        title="Updated Task",
        description="Description 1",
        completed=False,
        priority=1,
    )
    uow.tasks.update.return_value = updated_task

    task = service.update_task(1, task_data)

    assert task == updated_task
    assert task.title == "Updated Task"
    uow.tasks.update.assert_called_once_with(1, task_data)
    uow.commit.assert_called_once_with()


def test_update_task_not_found():
    uow, service = make_service()
    task_data = TaskUpdate(title="Updated Task")
    uow.tasks.update.return_value = None

    with pytest.raises(TaskNotFoundError, match="Task not found"):
        service.update_task(999, task_data)

    uow.commit.assert_not_called()


def test_create_task_propagates_repository_error():
    uow, service = make_service()
    task_data: TaskCreate = TaskCreate.model_validate({
        "title": "Task 1",
        "description": "Description 1",
    })
    uow.tasks.create.side_effect = RuntimeError("Database failure")

    with pytest.raises(RuntimeError, match="Database failure"):
        service.create_task(task_data)

    uow.tasks.create.assert_called_once_with(task_data)
    uow.history.create.assert_not_called()
    uow.commit.assert_not_called()


def test_update_task_propagates_repository_error():
    uow, service = make_service()
    task_data = TaskUpdate(title="Updated Task")
    uow.tasks.update.side_effect = RuntimeError("Database failure")

    with pytest.raises(RuntimeError, match="Database failure"):
        service.update_task(1, task_data)

    uow.tasks.update.assert_called_once_with(1, task_data)
    uow.commit.assert_not_called()


def test_delete_task_propagates_repository_error():
    uow, service = make_service()
    uow.tasks.delete.side_effect = RuntimeError("Database failure")

    with pytest.raises(RuntimeError, match="Database failure"):
        service.delete_task(1)

    uow.tasks.delete.assert_called_once_with(1)
    uow.commit.assert_not_called()


def test_create_task_does_not_commit_when_history_creation_fails():
    uow, service = make_service()
    uow.db = MagicMock()
    task_data: TaskCreate = TaskCreate.model_validate({
        "title": "Task 1",
        "description": "Description 1",
    })
    task = make_task()

    def create_task(_task_data):
        uow.db.flush()
        return task

    uow.tasks.create.side_effect = create_task
    uow.history.create.side_effect = SQLAlchemyError("History error")

    with pytest.raises(SQLAlchemyError, match="History error"):
        service.create_task(task_data)

    uow.db.flush.assert_called_once_with()
    uow.tasks.create.assert_called_once_with(task_data)
    uow.history.create.assert_called_once_with(
        task_id=1,
        action="created",
        details={"title": "Task 1"},
    )
    uow.commit.assert_not_called()