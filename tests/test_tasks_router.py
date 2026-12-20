import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.base import Base
from app.dependencies import get_task_service
from app.main import app
from app.services.task_service import TaskService
from app.unit_of_work.sqlalchemy_unit_of_work import SQLAlchemyUnitOfWork


@pytest.fixture
def client(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'router_tasks.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)

    session_factory = sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False,
    )

    def override_task_service():
        db = session_factory()
        uow = SQLAlchemyUnitOfWork(db)
        return TaskService(uow)

    original_overrides = app.dependency_overrides.copy()
    app.dependency_overrides[get_task_service] = override_task_service

    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(original_overrides)
        engine.dispose()


def test_get_tasks_empty(client: TestClient):
    response = client.get("/tasks")

    assert response.status_code == 200
    assert response.json() == []


def test_get_tasks_accepts_priority_3(client: TestClient):
    response = client.get("/tasks", params={"priority": 3})

    assert response.status_code == 200


@pytest.mark.parametrize("priority", [0, 6])
def test_get_tasks_rejects_priority_out_of_range(
    client: TestClient,
    priority: int,
):
    response = client.get("/tasks", params={"priority": priority})

    assert response.status_code == 422


def test_get_tasks_rejects_negative_skip(client: TestClient):
    response = client.get("/tasks", params={"skip": -1})

    assert response.status_code == 422


@pytest.mark.parametrize("limit", [0, 101])
def test_get_tasks_rejects_invalid_limit(client: TestClient, limit: int):
    response = client.get("/tasks", params={"limit": limit})

    assert response.status_code == 422


def test_get_tasks_accepts_completed_false(client: TestClient):
    response = client.get("/tasks", params={"completed": "false"})

    assert response.status_code == 200


def test_create_task_returns_201(client: TestClient):
    payload = {"title": "Practicar TestClient", "description": "Ejercicio 5.7"}
    response = client.post("/tasks", json=payload)

    assert response.status_code == 201
    data = response.json()
    assert data["title"] == "Practicar TestClient"
    assert data["description"] == "Ejercicio 5.7"
    assert "id" in data
    assert data["completed"] is False
    assert data["priority"] == 1


def test_create_task_accepts_priority(client: TestClient):
    response = client.post("/tasks", json={"title": "Tarea prioritaria", "priority": 5})

    assert response.status_code == 201
    assert response.json()["priority"] == 5


@pytest.mark.parametrize("priority", [0, 6])
def test_create_task_rejects_priority_out_of_range(client: TestClient, priority: int):
    response = client.post(
        "/tasks",
        json={"title": "Tarea inválida", "priority": priority},
    )

    assert response.status_code == 422


def test_create_task_invalid_title_returns_422(client: TestClient):
    response = client.post("/tasks", json={"title": "Hi"})

    assert response.status_code == 422


def test_get_task_by_id_found(client: TestClient):
    created = client.post("/tasks", json={"title": "Tarea existente"}).json()
    task_id = created["id"]

    response = client.get(f"/tasks/{task_id}")
    assert response.status_code == 200
    assert response.json()["id"] == task_id
    assert response.json()["title"] == "Tarea existente"


def test_get_task_by_id_not_found(client: TestClient):
    response = client.get("/tasks/999999")
    assert response.status_code == 404


def test_update_task_found(client: TestClient):
    created = client.post("/tasks", json={"title": "Título inicial"}).json()
    task_id = created["id"]

    response = client.patch(f"/tasks/{task_id}", json={"title": "Título actualizado"})
    assert response.status_code == 200
    assert response.json()["title"] == "Título actualizado"


def test_update_task_priority(client: TestClient):
    created = client.post("/tasks", json={"title": "Tarea"}).json()

    response = client.patch(f"/tasks/{created['id']}", json={"priority": 4})

    assert response.status_code == 200
    assert response.json()["priority"] == 4


@pytest.mark.parametrize("priority", [0, 6, None])
def test_update_task_rejects_invalid_priority(client: TestClient, priority: int | None):
    created = client.post("/tasks", json={"title": "Tarea"}).json()

    response = client.patch(
        f"/tasks/{created['id']}",
        json={"priority": priority},
    )

    assert response.status_code == 422


def test_update_task_not_found(client: TestClient):
    response = client.patch("/tasks/999999", json={"title": "No existe"})
    assert response.status_code == 404


def test_update_task_rejects_null_title(client: TestClient):
    created = client.post("/tasks", json={"title": "Estudiar Python"}).json()

    response = client.patch(f"/tasks/{created['id']}", json={"title": None})

    assert response.status_code == 422


def test_update_task_preserves_unmodified_fields(client: TestClient):
    created = client.post(
        "/tasks",
        json={"title": "Estudiar Python", "description": "Practicar FastAPI"},
    ).json()

    response = client.patch(
        f"/tasks/{created['id']}",
        json={"completed": True},
    )

    assert response.status_code == 200
    assert response.json() == {
        "id": created["id"],
        "title": "Estudiar Python",
        "description": "Practicar FastAPI",
        "completed": True,
        "priority": 1,
    }


def test_delete_task_found(client: TestClient):
    created = client.post("/tasks", json={"title": "Para eliminar"}).json()
    task_id = created["id"]

    response = client.delete(f"/tasks/{task_id}")
    assert response.status_code == 204
    assert response.content == b""


def test_delete_task_not_found(client: TestClient):
    response = client.delete("/tasks/999999")
    assert response.status_code == 404


@pytest.fixture
def tasks_with_filters(client: TestClient):
    task_data = [
        {"title": "Pendiente uno", "priority": 1, "completed": False},
        {"title": "Completada prioridad tres", "priority": 3, "completed": True},
        {"title": "Pendiente prioridad tres", "priority": 3, "completed": False},
        {"title": "Pendiente dos", "priority": 2, "completed": False},
        {"title": "Completada cuatro", "priority": 4, "completed": True},
    ]

    created_tasks = []

    for data in task_data:
        payload = {
            "title": data["title"],
            "priority": data["priority"],
        }
        response = client.post("/tasks", json=payload)
        assert response.status_code == 201

        task = response.json()

        if data["completed"]:
            response = client.patch(
                f"/tasks/{task['id']}",
                json={"completed": True},
            )
            assert response.status_code == 200
            task = response.json()

        created_tasks.append(task)

    return created_tasks


def test_get_tasks_completed_false_filters_pending_tasks(
    client: TestClient,
    tasks_with_filters,
):
    response = client.get("/tasks", params={"completed": "false"})

    assert response.status_code == 200

    tasks = response.json()
    assert [task["title"] for task in tasks] == [
        "Pendiente uno",
        "Pendiente prioridad tres",
        "Pendiente dos",
    ]


def test_get_tasks_completed_true_filters_completed_tasks(
    client: TestClient,
    tasks_with_filters,
):
    response = client.get("/tasks", params={"completed": "true"})

    assert response.status_code == 200

    tasks = response.json()
    assert [task["title"] for task in tasks] == [
        "Completada prioridad tres",
        "Completada cuatro",
    ]


def test_get_tasks_priority_three_filters_exact_priority(
    client: TestClient,
    tasks_with_filters,
):
    response = client.get("/tasks", params={"priority": 3})

    assert response.status_code == 200

    tasks = response.json()
    assert [task["title"] for task in tasks] == [
        "Completada prioridad tres",
        "Pendiente prioridad tres",
    ]


def test_get_tasks_combines_completed_false_and_priority_three(
    client: TestClient,
    tasks_with_filters,
):
    response = client.get(
        "/tasks",
        params={"completed": "false", "priority": 3},
    )

    assert response.status_code == 200

    tasks = response.json()
    assert len(tasks) == 1
    assert tasks[0]["title"] == "Pendiente prioridad tres"
    assert tasks[0]["completed"] is False
    assert tasks[0]["priority"] == 3


def test_get_tasks_skip_and_limit_respect_id_order(
    client: TestClient,
    tasks_with_filters,
):
    response = client.get(
        "/tasks",
        params={"skip": 1, "limit": 2},
    )

    assert response.status_code == 200

    tasks = response.json()
    assert len(tasks) == 2

    ordered_ids = [task["id"] for task in tasks_with_filters]
    assert [task["id"] for task in tasks] == ordered_ids[1:3]


def test_get_tasks_priority_five_returns_empty(client: TestClient):
    response = client.get("/tasks", params={"priority": 5})

    assert response.status_code == 200
    assert response.json() == []
