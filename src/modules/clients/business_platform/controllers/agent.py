import uuid
import logging
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi import APIRouter, Depends, Form, HTTPException, Request

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.token_security import get_current_user_optional

def agent(business_router: APIRouter, templates: Jinja2Templates):
    @business_router.get("/business/agent", response_class=HTMLResponse)
    async def get_agent_home(request: Request, current_user: dict = Depends(get_current_user_optional)):
        """Стартовая страница агента или редирект на дашборд"""
        if not current_user:
            return RedirectResponse(url="/business/login", status_code=303)

        raw_business_id = current_user.get("business_id")
        if not raw_business_id:
            return RedirectResponse(url="/business/login", status_code=303)
        raw_business_id = current_user.get("business_id")

        business_id = str(raw_business_id) 
        
        is_owner = False
        if current_user:
            owner_mxr = current_user.get("mxr")
            # if owner_mxr and owner_mxr == mxr:
            #     is_owner = True

        raw_agent_id = current_user.get("agent_id")
        if raw_agent_id:
            rows = await db_conn.execute_query("""
                SELECT agent_id FROM bots.agent_configs WHERE business_id = $1;
            """, params=(business_id,))
            agent_id = rows[0]["agent_id"] if rows else None

            return templates.TemplateResponse(
                "agent/agent.html", {"request": request, "agent_id": agent_id, "is_owner": is_owner})
        
        return templates.TemplateResponse(
            "agent/agent.html", {"request": request, "agent_id": None, "is_owner": is_owner})



    @business_router.get("/business/agent/create", response_class=HTMLResponse)
    async def get_create_agent(request: Request, current_user: dict = Depends(get_current_user_optional)):
        """Форма создания нового агента"""
        business_id = str(current_user.get("business_id"))
        if not business_id:
            return RedirectResponse(url=f"/business/login", status_code=303)
        
        return templates.TemplateResponse("agent/agent-create.html", {"request": request})


    @business_router.post("/business/agent/create")
    async def post_create_agent(
        request: Request,
        agent_name: str = Form(...),
        bot_style: str = Form(...),
        current_user: dict = Depends(get_current_user_optional),
    ):
        business_id = str(current_user.get("business_id"))
        if not business_id:
            return RedirectResponse("/business/login", status_code=303)

        # Проверяем, есть ли уже agent_id
        result = await db_conn.execute_query("""
            SELECT agent_id FROM bots.agent_configs WHERE business_id = $1
        """, params=(business_id,))
        agent_id = result[0]["agent_id"] if result else str(uuid.uuid4())

        # UPSERT в одну операцию
        await db_conn.execute_query("""
                INSERT INTO bots.agent_configs
                    (business_id, agent_id, agent_name, agent_style)
                VALUES ($1, $2, $3, $4)
                ON CONFLICT (business_id, agent_id)
                DO UPDATE SET
                    agent_name = EXCLUDED.agent_name,
                    agent_style = EXCLUDED.agent_style;
            """,
            params=(
                business_id,
                agent_id,
                agent_name,
                bot_style,
            ), fetch=False)

        # Обновим таблицу businesses
        await db_conn.execute_query("""
                UPDATE managers_and_businesses.businesses
                SET agent_id = $1
                WHERE business_id = $2;
            """, params=(agent_id, business_id), fetch=False)
        
        return RedirectResponse("/business/agent", status_code=303)


    # @business_router.get("/business/agent/dashboard", response_class=HTMLResponse)
    # async def get_agent_dashboard(request: Request, current_user: dict = Depends(get_current_user_optional)):
    #     """Дашборд агента"""
    #     business_id = str(current_user.get("business_id"))
    #     if not business_id:
    #         return RedirectResponse(url=f"/business/login", status_code=303)
    #     try:
    #         result_agent_id = await db_conn.execute_query("""
    #             SELECT agent_id FROM bots.agent_configs WHERE business_id = $1;
    #         """, params=(business_id,))
    #         if not result_agent_id:
    #             return RedirectResponse(url="/business/agent", status_code=303)
    #         return templates.TemplateResponse("agent/agent-dashboard.html", {"request": request})
    #     except Exception as e:
    #         logging.error(f"Ошибка при получении дашборда агента: {e}")
    #         raise HTTPException(status_code=500, detail="Внутренняя ошибка сервера")
        

    @business_router.get("/business/agent/tariff", response_class=HTMLResponse)
    async def get_agent_tariff(request: Request, current_user: dict = Depends(get_current_user_optional)):
        """Тарифы"""
        business_id = str(current_user.get("business_id"))
        if not business_id:
            return RedirectResponse(url=f"/business/login", status_code=303)
        return templates.TemplateResponse("agent/agent-tariff.html", {"request": request})