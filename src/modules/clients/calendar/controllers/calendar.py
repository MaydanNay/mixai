from fastapi.responses import RedirectResponse
from fastapi import APIRouter, Cookie, Depends, Request
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlmodel import Session, select
from datetime import date, datetime, time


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

from sqlmodel import SQLModel, Field
from datetime import date, time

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
    async def calendar(request: Request, role: str | None = Cookie(None), current_user: dict = Depends(get_current_entity)):
        if current_user is None:
            login_map = {"business": "/business/login", "manager": "/manager/login", "user": "/login"}
            login_url = login_map.get(role or "", "/login")
            request.session["error"] = {
                "/business/login": "Авторизуйтесь как бизнес пожалуйста", "/manager/login": "Авторизуйтесь как менеджер пожалуйста", "/login": "Авторизуйтесь пожалуйста"
            }[login_url]

            return RedirectResponse(url=login_url, status_code=303)

        is_owner = bool(current_user.get("mxr"))

        # Формируем контекст для шаблона
        context = {"request": request, "role": role, "is_owner": is_owner,}

        # Добавляем специфичные для роли поля в контекст
        if role == "business":
            context["entity_id"] = str(current_user.get("business_id"))
            context["agent_id"]  = current_user.get("agent_id")
        elif role == "manager":
            context["entity_id"] = str(current_user.get("manager_id"))
        else:
            context["entity_id"] = str(current_user.get("user_id"))

        # Рендерим единый шаблон
        return templates.TemplateResponse("calendar.html", context)

    # Создание задачи
    @calendar_router.post("/calendar/tasks")
    async def create_task(task: Task, current_user: dict = Depends(get_current_entity), session: Session = Depends(get_session)):
        if current_user is None:
            raise HTTPException(status_code=401, detail="Unauthorized")

        role = current_user.get("role")
        entity_id = current_user.get("entity_id")

        new_task = Calendar(
            user_id=entity_id,
            role=role,
            title=task.title,
            description=task.description,
            start_date=task.start_date,
            end_date=task.end_date,
            start_time=task.start_time,
            end_time=task.end_time,
            status=task.status
        )

        session.add(new_task)
        session.commit()
        session.refresh(new_task)
        return new_task
    
        
    # Получение списка задач
    @calendar_router.get("/calendar/tasks")
    async def get_tasks(current_user: dict = Depends(get_current_entity), session: Session = Depends(get_session)):
        if current_user is None:
            raise HTTPException(status_code=401, detail="Unauthorized")

        role = current_user.get("role")
        entity_id = current_user.get("entity_id")

        query = select(Calendar).where(Calendar.user_id == entity_id, Calendar.role == role)
        tasks = session.exec(query).all()
        return tasks

    # Обновление задачи
    @calendar_router.put("/calendar/tasks/{task_id}")
    async def update_task(task_id: int, task: Task, current_user: dict = Depends(get_current_entity), session: Session = Depends(get_session)):
        if current_user is None:
            raise HTTPException(status_code=401, detail="Unauthorized")

        role = current_user.get("role")
        entity_id = current_user.get("entity_id")

        db_task = session.get(Calendar, task_id)
        if db_task is None or db_task.user_id != entity_id or db_task.role != role:
            raise HTTPException(status_code=404, detail="Task not found")

        db_task.title = task.title
        db_task.description = task.description
        db_task.start_date = task.start_date
        db_task.end_date = task.end_date
        db_task.start_time = task.start_time
        db_task.end_time = task.end_time
        db_task.status = task.status

        session.add(db_task)
        session.commit()
        session.refresh(db_task)
        return db_task

    # Удаление задачи
    @calendar_router.delete("/calendar/tasks/{task_id}")
    async def delete_task(task_id: int, current_user: dict = Depends(get_current_entity), session: Session = Depends(get_session)):
        if current_user is None:
            raise HTTPException(status_code=401, detail="Unauthorized")

        role = current_user.get("role")
        entity_id = current_user.get("entity_id")

        db_task = session.get(Calendar, task_id)
        if db_task is None or db_task.user_id != entity_id or db_task.role != role:
            raise HTTPException(status_code=404, detail="Task not found")

        session.delete(db_task)
        session.commit()
        return {"message": "Task deleted"}