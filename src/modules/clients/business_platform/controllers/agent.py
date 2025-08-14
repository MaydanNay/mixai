import re
import uuid
import logging
import datetime
from pydantic import BaseModel
from fastapi.templating import Jinja2Templates
from fastapi import APIRouter, Depends, Form, Path, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity

ROLE_LABELS = {
    "main": "Главный агент",
    "consultant": "AI-консультант",
    "salesperson": "AI-продавец",
    "marketer": "AI-маркетолог",
    "recruiter": "AI-рекрутер",
}

class ShopAccess(BaseModel):
    access: bool

def agent(business_router: APIRouter, templates: Jinja2Templates):
    @business_router.get("/business/agent/create", response_class=HTMLResponse)
    async def get_create_agent(request: Request, current_user: dict = Depends(get_current_entity)):
        """Форма создания нового агента"""
        if not current_user or not current_user.get("business_id"):
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        
        is_owner = bool(current_user.get("mxr"))

        return templates.TemplateResponse("agent/agent-create.html", {
            "request": request, "is_owner": is_owner
        })


    @business_router.post("/business/agent/create")
    async def post_create_agent(
        request: Request,
        agent_role: str = Form(...),
        agent_name: str = Form(...),
        agent_style: str = Form(...),
        current_user: dict = Depends(get_current_entity),
    ):
        """Создаёт новый агент. Первый агент для business становится is_main=True и записывается в role.businesses.agent_id
        """
        if not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)

        made_main = False
        agent_id = str(uuid.uuid4())
        business_id = str(current_user.get("business_id"))
        submitted_role_key = (agent_role or "consultant").strip()
        submitted_role_label = ROLE_LABELS.get(submitted_role_key, submitted_role_key)

        # Очистка agent_style
        agent_style = re.sub(r'\s*\(.*\)\s*', '', (agent_style or '')).strip()

        try:
            # Проверяем, есть ли уже агенты у бизнеса
            existing = await db_conn.execute_query("""
                SELECT agent_id 
                FROM bots.agent_configs 
                WHERE business_id = $1
                ORDER BY created_at ASC
                LIMIT 1
            """, params=(business_id,), fetch=True)
        except Exception as e:
            logging.error(f"Ошибка при выборке agent_configs для business_id={business_id}: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail="Ошибка доступа к базе данных")
        
        is_first_guess = not bool(existing)
        
        # Если это первый агент — принудительно делаем роль "main"
        role_key = "main" if is_first_guess else submitted_role_key
        role_label = ROLE_LABELS.get(role_key, role_key)

        try:
            # Создаем AI-агента
            created_at = datetime.datetime.now(datetime.timezone.utc)
            await db_conn.execute_query("""
                INSERT INTO bots.agent_configs (
                    business_id, agent_id, agent_role, agent_name, agent_style, is_main, created_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7)
            """, params=(business_id, agent_id, role_label, agent_name, agent_style, is_first_guess, created_at), fetch=False)
        except Exception as e:
            logging.error(f"Ошибка при вставке / обновлении agent_configs для business_id={business_id}: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail="Ошибка создания агента")
        
        try:
            # Если это первый агент - делаем его primary в role.businesses
            res = await db_conn.execute_query("""
                UPDATE role.businesses
                    SET agent_id = $1
                WHERE business_id = $2 AND (agent_id IS NULL OR agent_id = '')
                RETURNING agent_id
            """, params=(agent_id, business_id), fetch=True)
            made_main = bool(res)
        except Exception as e:
            logging.error(f"Ошибка при обновлении businesses для business_id={business_id}: {e}", exc_info=True)
            request.session["warning"] = "Агент создан, но не удалось установить его как основной"
    
        # На всякий случай: сбросить is_main у других (защита от состояния гонки)
        if made_main:
            try:
                await db_conn.execute_query("""
                    UPDATE bots.agent_configs
                        SET is_main = TRUE, agent_role = $1
                    WHERE business_id = $2 AND agent_id = $3
                """, params=(ROLE_LABELS['main'], business_id, agent_id), fetch=False)

                # Защита от несогласованных записей - сбросить is_main у других
                await db_conn.execute_query("""
                    UPDATE bots.agent_configs
                        SET is_main = FALSE
                    WHERE business_id = $1 AND agent_id <> $2
                """, params=(business_id, agent_id), fetch=False)
            except Exception as e:
                logging.warning(f"Не удалось сбросить is_main у других агентов для business_id={business_id}: {e}")
                request.session["warning"] = "Агент создан, но не удалось пометить его как основной"

        request.session["success"] = "AI-агент успешно создан"
        return RedirectResponse("/business/agents", status_code=303)


    @business_router.get("/business/agent/dashboard", response_class=HTMLResponse)
    async def get_agent_home(request: Request, current_user: dict = Depends(get_current_entity)):
        """Страница агента"""
        if not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        
        # Проверяем, есть ли AI-агент
        agent_role = None
        is_owner = bool(current_user.get("mxr"))
        agent_id = current_user.get("agent_id")
        business_id = current_user.get("business_id")
        rows = await db_conn.execute_query("""
            SELECT agent_role 
            FROM bots.agent_configs
            WHERE business_id = $1 AND agent_id = $2
        """, params=(business_id, agent_id,), fetch=True)
        if rows:
            agent_role = rows[0].get("agent_role")

        return templates.TemplateResponse("agent/dashboard-agents.html", {
            "request": request, "agent_id": agent_id, "agent_role": agent_role, "is_owner": is_owner
        })


    @business_router.get("/business/agents", response_class=HTMLResponse)
    async def get_agents(request: Request, current_user: dict = Depends(get_current_entity)):
        """Список всех агентов для текущего бизнеса"""
        if not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        
        business_id = str(current_user.get("business_id"))

        try:
            # Проверяем, есть ли AI-агент
            rows = await db_conn.execute_query("""
                SELECT agent_id, agent_name, agent_role, agent_active, agent_icon, is_main, created_at
                FROM bots.agent_configs
                WHERE business_id = $1
                ORDER BY 
                    is_main DESC, created_at ASC
            """, params=(business_id,), fetch=True)
        except Exception as e:
            logging.error(f"Ошибка при получении agents для business_id={business_id}: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail="Ошибка получения агентов")

        agents = rows or []

        return templates.TemplateResponse("agent/agents.html", {
            "request": request, "agents": agents, "current_user": current_user,
        })


    @business_router.get("/business/agent/knowledge", response_class=HTMLResponse)
    async def get_agent_knowledge(request: Request, current_user: dict = Depends(get_current_entity)):
        """Знания AI-агента"""
        if not current_user or not current_user.get("business_id"):
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        
        return templates.TemplateResponse("agent/agent-knowledge.html", {"request": request})
    

    @business_router.get("/business/agent/access", response_class=HTMLResponse)
    async def get_agent_access(request: Request, current_user: dict = Depends(get_current_entity)):
        """Знания AI-агента"""
        if not current_user or not current_user.get("business_id"):
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        
        return templates.TemplateResponse("agent/agent-access.html", 
            {"request": request, "agent_id": current_user.get("agent_id")}
        )


    @business_router.get("/business/agent/{agent_id}", response_class=HTMLResponse)
    async def get_agent_page(request: Request, agent_id: str, current_user: dict = Depends(get_current_entity)):
        """Страница конкретного агента (просмотр / переключение активности)"""
        if not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)

        agent_id = str(agent_id)
        business_id = str(current_user.get("business_id"))

        try:
            rows = await db_conn.execute_query("""
                SELECT agent_id, agent_name, agent_style, agent_role, agent_active, agent_icon, is_main, created_at
                FROM bots.agent_configs
                WHERE business_id = $1 AND agent_id = $2
                LIMIT 1
            """, params=(business_id, agent_id), fetch=True)
        except Exception as e:
            logging.error(f"Ошибка при получении агента {agent_id} для business_id={business_id}: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail="Ошибка получения агента")

        if not rows:
            request.session["error"] = "Агент не найден или не принадлежит вашему бизнесу"
            return RedirectResponse(url="/business/agents", status_code=303)

        return templates.TemplateResponse("agent/agent.html", {
            "request": request, "agent": rows[0]
        })
    

    @business_router.post("/business/agent/{agent_id}/delete")
    async def delete_agent(agent_id: str, request: Request, current_user: dict = Depends(get_current_entity)):
        """Удалить AI-агента"""
        """Удалить конкретного AI-агента; если удаляем основной — повышаем в статусе самый ранний оставшийся агент"""
        if not current_user or not current_user.get("business_id"):
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)

        agent_id = str(agent_id)
        business_id = str(current_user["business_id"])

        try:
            # Убедимся, что агент принадлежит бизнесу
            row = await db_conn.execute_query("""
                SELECT agent_id, is_main
                FROM bots.agent_configs
                WHERE business_id = $1 AND agent_id = $2
            """, params=(business_id, agent_id), fetch=True)
            if not row:
                request.session["error"] = "Агент не найден или не принадлежит вашему бизнесу"
                return RedirectResponse(url="/business/agents", status_code=303)

            was_main = bool(row[0].get("is_main", False))

            # Удаляем все данные агента в bot_configs
            await db_conn.execute_query("""
                DELETE FROM bots.agent_configs
                WHERE business_id = $1 AND agent_id = $2
            """, params=(business_id, agent_id), fetch=False)

            if was_main:
                # Находим самый ранний оставшийся агент и делаем его основным
                new_main = await db_conn.execute_query("""
                    SELECT agent_id
                    FROM bots.agent_configs
                    WHERE business_id = $1
                    ORDER BY created_at ASC
                    LIMIT 1
                """, params=(business_id,), fetch=True)

                if new_main:
                    new_main_id = new_main[0]["agent_id"]
                    await db_conn.execute_query("""
                        UPDATE bots.agent_configs
                            SET is_main = TRUE
                        WHERE agent_id = $1
                    """, params=(new_main_id,), fetch=False)

                    await db_conn.execute_query("""
                        UPDATE role.businesses
                            SET agent_id = $1
                        WHERE business_id = $2
                    """, params=(new_main_id, business_id), fetch=False)
                else:
                    # Агентов больше нет - сбрасываем agent_id в бизнесе
                    await db_conn.execute_query("""
                        UPDATE role.businesses
                            SET agent_id = NULL
                        WHERE business_id = $1
                    """, params=(business_id,), fetch=False)
        except Exception as e:
            logging.error(f"Ошибка при удалении AI-агента для business_id={business_id}: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail="Не удалось удалить AI-агента")

        # Сообщение об успешном удалении
        request.session["success"] = "AI-агент успешно удалён"
        return RedirectResponse(url="/business/agents", status_code=303)


    @business_router.post("/business/agent/{agent_id}/toggle_active", response_class=JSONResponse)
    async def toggle_agent_active(agent_id: str, request: Request, current_user: dict = Depends(get_current_entity)):
        """Toggle agent_active (AJAX)"""
        if not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
    
        # agent_id = str(agent_id)
        business_id = str(current_user.get("business_id"))
        
        # Проверяем принадлежность агента компании и текущий статус
        row = await db_conn.execute_query("""
            SELECT agent_active 
            FROM bots.agent_configs
            WHERE business_id = $1 AND agent_id = $2
        """, params=(business_id, agent_id,), fetch=True)
        if not row:
            raise HTTPException(status_code=404, detail="Agent not found")

        current = row[0].get("agent_active", False)
        new_val = not bool(current)
        await db_conn.execute_query("""
            UPDATE bots.agent_configs 
                SET agent_active = $3, updated_at = $4
            WHERE business_id = $1 AND agent_id = $2
        """, params=(business_id, agent_id, new_val, datetime.datetime.now(datetime.timezone.utc)), fetch=False)

        return JSONResponse({"ok": True, "agent_id": agent_id, "agent_active": new_val})


    @business_router.get("/business/agent/{agent_id}/shop-access")
    async def get_shop_access(agent_id: str = Path(...)):
        agent_id = str(agent_id)

        # Извлекает статус доступа из БД
        row = await db_conn.execute_query("""
            SELECT is_access_get_shop
            FROM bots.agent_configs 
            WHERE agent_id = $1
        """, (agent_id,))
        if not row:
            return {"access": False}
        
        return {"access": bool(row[0].get("is_access_get_shop"))}

    @business_router.put("/business/agent/{agent_id}/shop-access")
    async def set_shop_access(agent_id: str = Path(...), payload: ShopAccess = ...):
        agent_id = str(agent_id)

        # Обновляем статус доступа в БД
        result = await db_conn.execute_query("""
            UPDATE bots.agent_configs 
                SET is_access_get_shop = $1 
            WHERE agent_id = $2 
            RETURNING agent_id
        """, (payload.access, agent_id))
        if not result:
            raise HTTPException(status_code=404, detail="Business not found")
        
        return JSONResponse(content={"access": payload.access})


    @business_router.get("/business/agent/{agent_id}/calendar-access")
    async def get_shop_access(agent_id: str = Path(...)):
        agent_id = str(agent_id)

        # Извлекает статус доступа из БД
        row = await db_conn.execute_query("""
            SELECT is_access_get_calendar
            FROM bots.agent_configs 
            WHERE agent_id = $1
        """, (agent_id,))
        if not row:
            return {"access": False}
        
        return {"access": bool(row[0].get("is_access_get_calendar"))}

    @business_router.put("/business/agent/{agent_id}/calendar-access")
    async def set_shop_access(agent_id: str = Path(...), payload: ShopAccess = ...):
        agent_id = str(agent_id)

        # Обновляем статус доступа в БД
        result = await db_conn.execute_query("""
            UPDATE bots.agent_configs 
                SET is_access_get_calendar = $1 
            WHERE agent_id = $2 
            RETURNING agent_id
        """, (payload.access, agent_id))
        if not result:
            raise HTTPException(status_code=404, detail="Business not found")
        
        return JSONResponse(content={"access": payload.access})
    






    

    @business_router.get("/business/agent/tariff", response_class=HTMLResponse)
    async def get_agent_tariff(request: Request, current_user: dict = Depends(get_current_entity)):
        """Тарифы"""
        if not current_user or not current_user.get("business_id"):
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        
        return templates.TemplateResponse("agent/agent-tariff.html", {"request": request})