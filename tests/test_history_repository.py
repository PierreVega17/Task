from unittest.mock import MagicMock
import pytest
from sqlalchemy.exc import SQLAlchemyError

from app.repositories.history_repository import HistoryRepository


def make_repository():
    db = MagicMock()
    return db, HistoryRepository(db)


def test_create_history_success():
    db, repository = make_repository()

    history = repository.create(
        task_id=1,
        action="created",
        details={"title": "Task 1"},
    )

    assert history.task_id == 1
    assert history.action == "created"
    assert history.details == {"title": "Task 1"}
    db.add.assert_called_once_with(history)
    db.flush.assert_called_once_with()


def test_create_history_without_details():
    db, repository = make_repository()

    history = repository.create(
        task_id=1,
        action="deleted",
    )

    assert history.details == {}
    db.add.assert_called_once_with(history)
    db.flush.assert_called_once_with()


def test_create_history_raises_database_error():
    db, repository = make_repository()
    db.flush.side_effect = SQLAlchemyError("Database error")

    with pytest.raises(SQLAlchemyError, match="Database error"):
        repository.create(
            task_id=1,
            action="created",
            details={"title": "Task 1"},
        )

    db.add.assert_called_once()
    db.flush.assert_called_once_with()