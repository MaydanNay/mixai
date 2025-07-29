from pydantic import BaseModel
from sqlmodel import SQLModel, Field
from datetime import date, datetime, time
from fastapi.responses import RedirectResponse
from fastapi import APIRouter, Cookie, Depends, Request, Depends, HTTPException

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity

# Модель задачи для валидации данных
class Task(BaseModel):
    title: str
    description: str | None = None
    start_date: date
    end_date: date | None = None
    start_time: time
    end_time: time | None = None
    status: str = "none"

class Calendar(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    user_id: str
    role: str
    title: str
    description: str | None = None
    start_date: date
    end_date: date | None = None
    start_time: time
    end_time: time | None = None
    status: str = "none"
    created_at: datetime | None = Field(default_factory=datetime.utcnow)
    updated_at: datetime | None = Field(default_factory=datetime.utcnow, sa_column_kwargs={"onupdate": datetime.utcnow})


def calendar(calendar_router: APIRouter, templates):
    @calendar_router.get("/calendar")
    async def get_calendar(
        request: Request, 
        role: str | None = Cookie(None), 
        current_user: dict = Depends(get_current_entity)
    ):
        if current_user is None:
            login_map = {
                "business": "/business/login", 
                "manager": "/manager/login", 
                "user": "/login"
            }
            login_url = login_map.get(role or "", "/login")
            request.session["error"] = {
                "/business/login": "Авторизуйтесь как бизнес пожалуйста", 
                "/manager/login": "Авторизуйтесь как менеджер пожалуйста", 
                "/login": "Авторизуйтесь пожалуйста"
            }[login_url]
            return RedirectResponse(url=login_url, status_code=303)

        is_owner = bool(current_user.get("mxr"))
        context = {"request": request, "role": role, "is_owner": is_owner,}

        # Добавляем специфичные для роли поля в контекст
        if role == "business":
            context["entity_id"] = str(current_user.get("business_id"))
            context["agent_id"]  = current_user.get("agent_id")
        elif role == "manager":
            context["entity_id"] = str(current_user.get("manager_id"))
        else:
            context["entity_id"] = str(current_user.get("user_id"))

        return templates.TemplateResponse("calendar.html", context)



    @calendar_router.post("/calendar/tasks")
    async def create_task(task: Task, current_user: dict = Depends(get_current_entity)):
        """Создание задачи"""
        if current_user is None:
            raise HTTPException(status_code=401, detail="Unauthorized")

        role = current_user.get("role")
        entity_id = current_user.get("entity_id")

        # Сохранение в БД
        result = await db_conn.execute_query("""
            INSERT INTO mxr.calendar (user_id, role, title, description,
                start_date, end_date, start_time, end_time, status)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
            RETURNING *;
        """, params = (entity_id, role, task.title, task.description, task.start_date, 
            task.end_date, task.start_time, task.end_time, task.status), fetch=True)
        record = result[0]

        return dict(record)



    @calendar_router.get("/calendar/tasks")
    async def get_tasks(current_user: dict = Depends(get_current_entity)):
        """Получение списка задач"""
        if current_user is None:
            raise HTTPException(status_code=401, detail="Unauthorized")

        role = current_user.get("role")
        entity_id = current_user.get("entity_id")

        rows = await db_conn.execute_query("""
            SELECT id, user_id, role, title, description,
                start_date, end_date, start_time, end_time,
                status, created_at, updated_at
            FROM mxr.calendar
            WHERE user_id = $1 AND role = $2
            ORDER BY start_date, start_time;
        """, (entity_id, role), fetch=True)

        return [dict(r) for r in rows]



    @calendar_router.put("/calendar/tasks/{task_id}")
    async def update_task(task_id: int, task: Task, current_user: dict = Depends(get_current_entity)):
        """Обновление задачи"""
        if current_user is None:
            raise HTTPException(status_code=401, detail="Unauthorized")

        role = current_user.get("role")
        entity_id = current_user.get("entity_id")

        result = await db_conn.execute_query("""
            UPDATE mxr.calendar
            SET title = $1, description = $2, start_date = $3, end_date = $4, 
                start_time = $5, end_time = $6, status = $7, updated_at = CURRENT_TIMESTAMP
            WHERE id = $8 AND user_id = $9 AND role = $10
            RETURNING *;
        """, params = (task.title, task.description, task.start_date, task.end_date,
            task.start_time, task.end_time, task.status, task_id, entity_id, role), fetch=True)
        if not result:
            raise HTTPException(status_code=404, detail="Task not found")
        
        return dict(result[0])



    @calendar_router.delete("/calendar/tasks/{task_id}")
    async def delete_task(task_id: int, current_user: dict = Depends(get_current_entity)):
        """Удаление задачи"""
        if current_user is None:
            raise HTTPException(status_code=401, detail="Unauthorized")

        role = current_user.get("role")
        entity_id = current_user.get("entity_id")

        result = await db_conn.execute_query("""
            DELETE FROM mxr.calendar
            WHERE id = $1 AND user_id = $2 AND role = $3
            RETURNING id;
        """, params = (task_id, entity_id, role), fetch=True)
        if not result:
            raise HTTPException(status_code=404, detail="Task not found")
        
        return {"deleted_id": result[0]["id"]}