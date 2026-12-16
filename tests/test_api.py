import pytest

pytestmark = pytest.mark.asyncio

VALID_TASK = {
    "title": "Test task",
    "description": "desc",
    "status": "todo",
    "priority": 3,
    "due_date": "2030-01-01",
}


# ---------- GET / ----------
async def test_health(client):
    r = await client.get("/")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


# ---------- GET /tasks ----------
async def test_list_tasks_empty(client):
    r = await client.get("/tasks")
    assert r.status_code == 200
    assert r.json() == []

async def test_list_tasks_filters(client):
    # создаём две задачи
    await client.post("/tasks", json={**VALID_TASK, "title": "alpha", "priority": 1})
    await client.post("/tasks", json={**VALID_TASK, "title": "beta", "priority": 5, "status": "done"})

    r = await client.get("/tasks", params={"priority": 1})
    assert r.status_code == 200
    assert len(r.json()) == 1
    assert r.json()[0]["title"] == "alpha"

    r = await client.get("/tasks", params={"status": "done"})
    assert len(r.json()) == 1
    assert r.json()[0]["title"] == "beta"

    r = await client.get("/tasks", params={"search": "alp"})
    assert len(r.json()) == 1

async def test_list_tasks_pagination(client):
    for i in range(5):
        await client.post("/tasks", json={**VALID_TASK, "title": f"t{i}"})
    r = await client.get("/tasks", params={"limit": 2, "offset": 1})
    assert r.status_code == 200
    assert len(r.json()) == 2

async def test_list_tasks_invalid_priority(client):
    r = await client.get("/tasks", params={"priority": 99})
    assert r.status_code == 422  # ge=1, le=5


# ---------- GET /tasks/stats ----------
async def test_stats_empty(client):
    r = await client.get("/tasks/stats")
    assert r.status_code == 200
    assert r.json() == {"total": 0, "todo": 0, "in_progress": 0, "done": 0, "overdue": 0}

async def test_stats_counts(client):
    await client.post("/tasks", json={**VALID_TASK, "title": "a", "status": "todo"})
    await client.post("/tasks", json={**VALID_TASK, "title": "b", "status": "in_progress"})
    await client.post("/tasks", json={**VALID_TASK, "title": "c", "status": "done"})
    await client.post("/tasks", json={**VALID_TASK, "title": "d", "status": "todo", "due_date": "2000-01-01"})

    r = await client.get("/tasks/stats")
    body = r.json()
    assert body["total"] == 4
    assert body["todo"] == 2
    assert body["in_progress"] == 1
    assert body["done"] == 1
    assert body["overdue"] == 1  # задача d просрочена


# ---------- GET /tasks/{id} ----------
async def test_get_task_ok(client):
    created = (await client.post("/tasks", json=VALID_TASK)).json()
    r = await client.get(f"/tasks/{created['id']}")
    assert r.status_code == 200
    assert r.json()["title"] == "Test task"

async def test_get_task_404(client):
    r = await client.get("/tasks/9999")
    assert r.status_code == 404
    assert r.json()["detail"] == "Task not found"


# ---------- POST /tasks ----------
async def test_create_task_201(client):
    r = await client.post("/tasks", json=VALID_TASK)
    assert r.status_code == 201
    body = r.json()
    assert body["title"] == "Test task"
    assert body["id"] is not None

async def test_create_task_duplicate_409(client):
    await client.post("/tasks", json=VALID_TASK)
    r = await client.post("/tasks", json=VALID_TASK)
    assert r.status_code == 409
    assert "already exists" in r.json()["detail"]

async def test_create_task_validation_422(client):
    bad = {**VALID_TASK, "priority": 99}
    r = await client.post("/tasks", json=bad)
    assert r.status_code == 422


# ---------- PUT /tasks/{id} ----------
async def test_replace_task_ok(client):
    created = (await client.post("/tasks", json=VALID_TASK)).json()
    new = {**VALID_TASK, "title": "Replaced", "priority": 5}
    r = await client.put(f"/tasks/{created['id']}", json=new)
    assert r.status_code == 200
    assert r.json()["title"] == "Replaced"
    assert r.json()["priority"] == 5

async def test_replace_task_404(client):
    r = await client.put("/tasks/9999", json=VALID_TASK)
    assert r.status_code == 404

async def test_replace_task_duplicate_409(client):
    a = (await client.post("/tasks", json=VALID_TASK)).json()
    b = (await client.post("/tasks", json={**VALID_TASK, "title": "other"})).json()
    r = await client.put(f"/tasks/{b['id']}", json={**VALID_TASK, "title": a["title"]})
    assert r.status_code == 409


# ---------- PATCH /tasks/{id} ----------
async def test_patch_task_partial(client):
    created = (await client.post("/tasks", json=VALID_TASK)).json()
    r = await client.patch(f"/tasks/{created['id']}", json={"priority": 5})
    assert r.status_code == 200
    assert r.json()["priority"] == 5
    assert r.json()["title"] == "Test task"  # не изменилось

async def test_patch_task_null_title_422(client):
    created = (await client.post("/tasks", json=VALID_TASK)).json()
    r = await client.patch(f"/tasks/{created['id']}", json={"title": None})
    assert r.status_code == 422

async def test_patch_task_null_status_422(client):
    created = (await client.post("/tasks", json=VALID_TASK)).json()
    r = await client.patch(f"/tasks/{created['id']}", json={"status": None})
    assert r.status_code == 422

async def test_patch_task_null_priority_422(client):
    created = (await client.post("/tasks", json=VALID_TASK)).json()
    r = await client.patch(f"/tasks/{created['id']}", json={"priority": None})
    assert r.status_code == 422

async def test_patch_task_404(client):
    r = await client.patch("/tasks/9999", json={"priority": 3})
    assert r.status_code == 404


# ---------- POST /tasks/{id}/complete ----------
async def test_complete_task_ok(client):
    created = (await client.post("/tasks", json=VALID_TASK)).json()
    r = await client.post(f"/tasks/{created['id']}/complete")
    assert r.status_code == 200
    assert r.json()["status"] == "done"

async def test_complete_task_already_done_409(client):
    created = (await client.post("/tasks", json={**VALID_TASK, "status": "done"})).json()
    r = await client.post(f"/tasks/{created['id']}/complete")
    assert r.status_code == 409

async def test_complete_task_404(client):
    r = await client.post("/tasks/9999/complete")
    assert r.status_code == 404


# ---------- DELETE /tasks/{id} ----------
async def test_delete_task_204(client):
    created = (await client.post("/tasks", json=VALID_TASK)).json()
    r = await client.delete(f"/tasks/{created['id']}")
    assert r.status_code == 204
    # повторный GET → 404
    r2 = await client.get(f"/tasks/{created['id']}")
    assert r2.status_code == 404

async def test_delete_task_404(client):
    r = await client.delete("/tasks/9999")
    assert r.status_code == 404