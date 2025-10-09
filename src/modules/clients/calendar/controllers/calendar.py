# src/modules/clients/calendar/controllers/calendar.py

import uuid
import logging
from uuid import UUID
from fastapi import status
from pydantic import BaseModel
from datetime import date, time
from asyncpg import UniqueViolationError
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi import APIRouter, Cookie, Request, Depends, HTTPException

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity
from src.modules.clients.calendar.controllers.indexer_qdrant import _delete_task_from_qdrant, _index_task_to_qdrant


async def authorization_check(request: Request, role: str, current_user: dict):
    if current_user is None:
        login_map = {
            "user": "/login",
            "business": "/business/login", 
        }
        login_url = login_map.get(role or "", "/login")
        request.session["error"] = {
            "/login": "Авторизуйтесь пожалуйста",
            "/business/login": "Авторизуйтесь как бизнес-аккаунт пожалуйста", 
        }[login_url]
        return RedirectResponse(url=login_url, status_code=303)
        
# Модель задачи для валидации данных
class Task(BaseModel):
    title: str
    description: str | None = None
    start_date: date
    end_date: date | None = None
    start_time: time
    end_time: time | None = None
    status: str = "none"

def get_user_id(role: str, current_user: dict) -> str:
    key = {
        "business": "business_id",
    }.get(role, "user_id")

    return str(current_user.get(key))


def calendar(calendar_router: APIRouter, templates):
    @calendar_router.get("/calendar")
    async def get_calendar(
        request: Request, 
        role: str | None = Cookie(None), 
        current_user: dict = Depends(get_current_entity)
    ):
        auth = await authorization_check(request, role, current_user)
        if isinstance(auth, RedirectResponse):
            return auth

        is_manager = current_user.get("is_manager")
        is_business = current_user.get("is_business")
        is_owner = bool(current_user.get("mxr"))
        context = {"request": request, "role": role, "is_owner": is_owner, "is_manager": is_manager, "is_business": is_business}

        # Добавляем специфичные для роли поля в контекст
        if role == "business":
            context["entity_id"] = str(current_user.get("business_id"))
            context["agent_id"]  = current_user.get("agent_id")
        elif role == "manager":
            context["entity_id"] = str(current_user.get("manager_id"))
        else:
            context["entity_id"] = str(current_user.get("user_id"))

        try:
            # Получаем задачи роли / пользователя
            rows = await db_conn.execute_query("""
                SELECT task_id, user_id, role, title, description,
                    start_date::text AS start_date, end_date::text AS end_date,
                    start_time::text AS start_time, end_time::text AS end_time,
                    status
                FROM mxr.calendar
                WHERE user_id = $1 AND role = $2
                ORDER BY 
                    start_date, 
                    start_time;
            """, (context["entity_id"], role), fetch=True)
            initial_tasks = [dict(r) for r in rows]
            context["initial_tasks"] = jsonable_encoder(initial_tasks)
        except Exception as e:
            logging.exception("Failed to preload calendar tasks for page: %s", e)
            context["initial_tasks"] = []

        return templates.TemplateResponse("calendar.html", context)


    @calendar_router.post("/calendar/tasks")
    async def create_task(
        request: Request, 
        task: Task, 
        role: str | None = Cookie(None), 
        current_user: dict = Depends(get_current_entity)
    ):
        """Создание задачи в календаре"""
        auth = await authorization_check(request, role, current_user)
        if isinstance(auth, RedirectResponse):
            return auth
        
        user_id = get_user_id(role, current_user)
        task_id = str(uuid.uuid4())

        try:
            result = await db_conn.execute_query("""
                INSERT INTO mxr.calendar (
                    user_id, role, task_id, title, description,
                    start_date, end_date, start_time, end_time, status
                ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
                RETURNING *;
            """, params = (user_id, role, task_id, task.title, task.description, task.start_date, 
                task.end_date, task.start_time, task.end_time, task.status), fetch=True)
        except UniqueViolationError:
            raise HTTPException(status_code=400, detail="Задача с таким ID уже существует")
        except Exception as e:
            raise HTTPException(500, detail=f"Ошибка БД: {e}")
        
        record = result[0]
        payload = jsonable_encoder(dict(record))

        try:
            # Индексируем в Qdrant
            await _index_task_to_qdrant(request, user_id, task_id, task.title, task.description)
        except Exception:
            logging.exception("calendar create: qdrant index failed for %s", task_id)

        return JSONResponse(status_code=status.HTTP_201_CREATED, content=payload)


    @calendar_router.get("/calendar/tasks")
    async def get_tasks(
        request: Request, 
        role: str | None = Cookie(None), 
        current_user: dict = Depends(get_current_entity)
    ):
        """Получение списка задач в календаре"""
        auth = await authorization_check(request, role, current_user)
        if isinstance(auth, RedirectResponse):
            return auth
        
        user_id = get_user_id(role, current_user)

        try:
            rows = await db_conn.execute_query("""
                SELECT task_id, user_id, role, title, description,
                    start_date, end_date, start_time, end_time,
                    status, created_at, updated_at
                FROM mxr.calendar
                WHERE user_id = $1 AND role = $2
                ORDER BY start_date, start_time;
            """, (user_id, role), fetch=True)
        except Exception as e:
            raise HTTPException(500, detail=f"Ошибка чтения из БД: {e}")
        
        return [dict(r) for r in rows]


    @calendar_router.put("/calendar/tasks/{task_id}")
    async def update_task(
        request: Request,
        task_id: UUID, 
        task: Task, 
        role: str | None = Cookie(None), 
        current_user: dict = Depends(get_current_entity)
    ):
        """Обновление задачи"""
        auth = await authorization_check(request, role, current_user)
        if isinstance(auth, RedirectResponse):
            return auth
        
        user_id = get_user_id(role, current_user)

        try:
            result = await db_conn.execute_query("""
                UPDATE mxr.calendar
                    SET title = $1, 
                        description = $2, 
                        start_date = $3, 
                        end_date = $4, 
                        start_time = $5, 
                        end_time = $6, 
                        status = $7,
                        updated_at = CURRENT_TIMESTAMP
                WHERE task_id = $8 AND user_id = $9 AND role = $10
                RETURNING *;
            """, params = (task.title, task.description, task.start_date, task.end_date, task.start_time, task.end_time, task.status, 
                task_id, user_id, role), fetch=True)
        except UniqueViolationError:
            raise HTTPException(status_code=400, detail="Задача с таким ID уже существует")
        except Exception as e:
            raise HTTPException(500, detail=f"Ошибка БД: {e}")
        if not result:
            raise HTTPException(status_code=404, detail="Task not found")

        rec = dict(result[0])

        try:
            # Удаляем старую индексацию
            await _delete_task_from_qdrant(request, user_id, str(task_id))

            # Индексируем обновлённую версию
            await _index_task_to_qdrant(request, user_id, str(task_id), task.title, task.description)
        except Exception:
            logging.exception("calendar update: qdrant reindex failed for %s", task_id)

        return rec


    @calendar_router.delete("/calendar/tasks/{task_id}")
    async def delete_task(
        request: Request, 
        task_id: UUID, 
        role: str | None = Cookie(None), 
        current_user: dict = Depends(get_current_entity)
    ):
        """Удаление задачи"""
        auth = await authorization_check(request, role, current_user)
        if isinstance(auth, RedirectResponse):
            return auth
        
        user_id = get_user_id(role, current_user)

        try:
            result = await db_conn.execute_query("""
                DELETE FROM mxr.calendar
                WHERE task_id = $1 AND user_id = $2 AND role = $3
                RETURNING task_id;
            """, params = (task_id, user_id, role), fetch=True)
        except Exception as e:
            raise HTTPException(400, detail=f"Ошибка БД при удалении: {e}")
        if not result:
            raise HTTPException(status_code=404, detail="Task not found")

        try:
            # Удаляем индексацию из Qdrant
            await _delete_task_from_qdrant(request, user_id, str(task_id))
        except Exception:
            logging.exception("calendar delete: qdrant cleanup failed for %s", task_id)


        return {"status": "ok"}