from contextlib import asynccontextmanager
from datetime import date
from typing import Optional

from fastapi import FastAPI, HTTPException, Depends, Query
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from database import init_db, get_db
from models import TaskModel
from schemas import Task, TaskIn, TaskPatch, TaskStats, TaskStatus


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield


app = FastAPI(
    title="Task Tracker Service",
    swagger_ui_parameters={"defaultModelsExpandDepth": -1},
    lifespan=lifespan,
)


async def get_task_or_404(task_id: int, db: AsyncSession) -> TaskModel:
    task = await db.get(TaskModel, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


async def commit_or_409(db: AsyncSession):
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status_code=409, detail="Task with this title already exists")


@app.get("/tasks", response_model=list[Task])
async def list_tasks(
    status: Optional[TaskStatus] = None,
    priority: Optional[int] = Query(default=None, ge=1, le=5),
    search: Optional[str] = Query(default=None, min_length=1, max_length=100),
    limit: int = Query(default=10, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    query = select(TaskModel).order_by(TaskModel.id)
    if status is not None:
        query = query.where(TaskModel.status == status.value)
    if priority is not None:
        query = query.where(TaskModel.priority == priority)
    if search is not None:
        query = query.where(TaskModel.title.ilike(f"%{search}%"))
    result = await db.execute(query.limit(limit).offset(offset))
    return result.scalars().all()


@app.get("/tasks/stats", response_model=TaskStats)
async def tasks_stats(db: AsyncSession = Depends(get_db)):
    rows = await db.execute(
        select(TaskModel.status, func.count()).group_by(TaskModel.status)
    )
    counts = {status: count for status, count in rows.all()}

    overdue = await db.scalar(
        select(func.count())
        .select_from(TaskModel)
        .where(TaskModel.due_date < date.today(), TaskModel.status != "done")
    )
    return TaskStats(
        total=sum(counts.values()),
        todo=counts.get("todo", 0),
        in_progress=counts.get("in_progress", 0),
        done=counts.get("done", 0),
        overdue=overdue or 0,
    )


@app.get("/tasks/{task_id}", response_model=Task)
async def get_task(task_id: int, db: AsyncSession = Depends(get_db)):
    return await get_task_or_404(task_id, db)


@app.post("/tasks", response_model=Task, status_code=201)
async def create_task(task: TaskIn, db: AsyncSession = Depends(get_db)):
    new_task = TaskModel(
        title=task.title,
        description=task.description,
        status=task.status.value,
        priority=task.priority,
        due_date=task.due_date,
    )
    db.add(new_task)
    await commit_or_409(db)
    await db.refresh(new_task)
    return new_task


@app.put("/tasks/{task_id}", response_model=Task)
async def replace_task(task_id: int, task: TaskIn, db: AsyncSession = Depends(get_db)):
    existing = await get_task_or_404(task_id, db)
    existing.title = task.title
    existing.description = task.description
    existing.status = task.status.value
    existing.priority = task.priority
    existing.due_date = task.due_date
    await commit_or_409(db)
    await db.refresh(existing)
    return existing


@app.patch("/tasks/{task_id}", response_model=Task)
async def patch_task(task_id: int, patch: TaskPatch, db: AsyncSession = Depends(get_db)):
    existing = await get_task_or_404(task_id, db)
    data = patch.model_dump(exclude_unset=True)
    if "title" in data and data["title"] is None:
        raise HTTPException(status_code=422, detail="title cannot be null")
    if "status" in data and data["status"] is None:
        raise HTTPException(status_code=422, detail="status cannot be null")
    if "priority" in data and data["priority"] is None:
        raise HTTPException(status_code=422, detail="priority cannot be null")
    for key, value in data.items():
        if key == "status":
            value = value.value
        setattr(existing, key, value)
    await commit_or_409(db)
    await db.refresh(existing)
    return existing


@app.post("/tasks/{task_id}/complete", response_model=Task)
async def complete_task(task_id: int, db: AsyncSession = Depends(get_db)):
    existing = await get_task_or_404(task_id, db)
    if existing.status == "done":
        raise HTTPException(status_code=409, detail="Task is already done")
    existing.status = "done"
    await db.commit()
    await db.refresh(existing)
    return existing


@app.delete("/tasks/{task_id}", status_code=204)
async def delete_task(task_id: int, db: AsyncSession = Depends(get_db)):
    existing = await get_task_or_404(task_id, db)
    await db.delete(existing)
    await db.commit()
    return None


@app.get("/")
def health():
    return {"status": "ok"}
