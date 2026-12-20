import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.base import Base
from app.models.task import Task
from app.models.task_history import TaskHistory
from app.repositories.history_repository import HistoryRepository
from app.schemas.task import TaskCreate
from app.services.task_service import TaskService
from app.unit_of_work.sqlalchemy_unit_of_work import SQLAlchemyUnitOfWork


@pytest.fixture
def session_factory(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'tasks.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)

    factory = sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False,
    )

    yield factory

    engine.dispose()


def test_create_task_and_history_success(session_factory):
    session = session_factory()
    uow = SQLAlchemyUnitOfWork(session)
    service = TaskService(uow)

    task_data = TaskCreate.model_validate({
        "title": "Test Task",
        "description": "This is a test task",
    })

    created_task = service.create_task(task_data)

    independent_session = session_factory()
    try:
        stored_task = independent_session.get(Task, created_task.id)
        stored_history = (
            independent_session.query(TaskHistory)
            .filter_by(task_id=created_task.id)
            .one()
        )

        assert stored_task is not None
        assert stored_task.title == "Test Task"
        assert stored_history.task_id == created_task.id
        assert stored_history.action == "created"
        assert stored_history.details == {"title": "Test Task"}
    finally:
        independent_session.close()


def test_create_task_rollbacks_when_history_fails(
    session_factory,
    monkeypatch,
):
    session = session_factory()
    uow = SQLAlchemyUnitOfWork(session)
    service = TaskService(uow)
    task_data = TaskCreate.model_validate({
        "title": "Test Task",
        "description": "This is a test task",
    })

    def fail_history_create(
        self,
        task_id,
        action,
        details=None,
    ):
        raise RuntimeError("History creation failed")

    monkeypatch.setattr(
        HistoryRepository,
        "create",
        fail_history_create,
    )

    with pytest.raises(
        RuntimeError,
        match="History creation failed",
    ):
        service.create_task(task_data)

    independent_session = session_factory()
    try:
        tasks = independent_session.query(Task).all()
        histories = independent_session.query(TaskHistory).all()

        assert tasks == []
        assert histories == []
    finally:
        independent_session.close()