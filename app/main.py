from fastapi import FastAPI

from app.routers.task_router import router as task_router

app = FastAPI(
    title="Task Management API",
    version="1.0.0",
)

app.include_router(task_router)


@app.get("/")
def root():
    return {"message": "Task Management API"}