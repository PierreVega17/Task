from unittest.mock import MagicMock

import pytest

from app.unit_of_work.sqlalchemy_unit_of_work import SQLAlchemyUnitOfWork


def test_unit_of_work_commits_and_closes_session():
    db = MagicMock()
    uow = SQLAlchemyUnitOfWork(db)

    with uow:
        uow.commit()

    db.commit.assert_called_once_with()
    db.rollback.assert_not_called()
    db.close.assert_called_once_with()


def test_unit_of_work_rolls_back_when_exception_occurs():
    db = MagicMock()
    uow = SQLAlchemyUnitOfWork(db)

    with pytest.raises(RuntimeError, match="Unexpected failure"):
        with uow:
            raise RuntimeError("Unexpected failure")

    db.rollback.assert_called_once_with()
    db.close.assert_called_once_with()
    db.commit.assert_not_called()


def test_unit_of_work_rolls_back_when_not_committed():
    db = MagicMock()
    uow = SQLAlchemyUnitOfWork(db)

    with uow:
        pass

    db.rollback.assert_called_once_with()
    db.close.assert_called_once_with()
    db.commit.assert_not_called()
