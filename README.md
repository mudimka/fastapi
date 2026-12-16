## Стек

- FastAPI
- SQLAlchemy 2.0 + aiosqlite
- Docker

## Структура проекта

- `main.py` эндпоинты FastAPI
- `database.py` подключение к БД (SQLAlchemy engine, сессии)
- `models.py` ORM-модели
- `schemas.py` Pydantic-схемы

## Эндпоинты

| Метод  | Путь                    | Описание                                              | Коды              |
|--------|-------------------------|-------------------------------------------------------|-------------------|
| GET    | `/`                     | healthcheck                                           | 200               |
| GET    | `/tasks`                | список; фильтры `status`, `priority`, `search`, пагинация `limit` (1-100, по умолчанию 10), `offset` | 200, 422 |
| GET    | `/tasks/stats`          | счётчики по статусам + просроченные (`overdue`)       | 200               |
| GET    | `/tasks/{id}`           | получить задачу                                       | 200, 404, 422     |
| POST   | `/tasks`                | создать задачу                                        | 201, 409, 422     |
| PUT    | `/tasks/{id}`           | полная замена                                         | 200, 404, 409, 422|
| PATCH  | `/tasks/{id}`           | частичное обновление                                  | 200, 404, 409, 422|
| POST   | `/tasks/{id}/complete`  | перевести в `done` (повторно нельзя)                  | 200, 404, 409     |
| DELETE | `/tasks/{id}`           | удалить                                               | 204, 404          |

## Правила

- `title`: 1-200 символов, уникальный (дубликат даёт 409)
- `description`: до 1000 символов, необязательное
- `status`: `todo` (по умолчанию) | `in_progress` | `done`
- `priority`: целое 1-5, по умолчанию 3
- `due_date`: дата `YYYY-MM-DD`, необязательная
- `overdue` в статистике: `due_date` в прошлом и статус не `done`

---

## Запуск через Docker (Рекомендуемый способ)

```bash
docker compose up --build
```

Сервис будет доступен `http://localhost:8000`, swagger `http://localhost:8000/docs`.

## Запуск локально

```bash
pip install -r requirements.txt
uvicorn main:app --reload
```
