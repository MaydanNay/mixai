import json
import uuid
import logging
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi import APIRouter, Depends, Form, HTTPException, Request

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.token_security import get_current_user_optional

def ai_agent(business_router: APIRouter, templates: Jinja2Templates):
    @business_router.get("/agent", response_class=HTMLResponse)
    async def get_agent_home(request: Request, current_user: dict = Depends(get_current_user_optional)):
        """Стартовая страница агента или редирект на дашборд.
        """
        business_id = str(current_user.get("business_id"))
        if not business_id:
            return RedirectResponse(url=f"/business/login", status_code=303)
        
        # agent_id = str(current_user.get("agent_id"))
        # if agent_id:
        #     return RedirectResponse(url=f"/agent/dashboard", status_code=303)
        # else:
        #     result_agent_id = await db_conn.execute_query("""
        #             SELECT agent_id FROM bots.agent_configs WHERE business_id = $1
        #         """, params=(business_id,)
        #     )
        #     if result_agent_id:
        #         return RedirectResponse(url=f"/agent/dashboard", status_code=303)

        result_agent_id = await db_conn.execute_query("""
            SELECT agent_id FROM bots.agent_configs WHERE business_id = $1
        """, params=(business_id,)
        )
        if result_agent_id:
            return RedirectResponse(url=f"/agent/dashboard", status_code=303)
        
        return templates.TemplateResponse("agent/agent.html", {"request": request})


    @business_router.get("/agent/create", response_class=HTMLResponse)
    async def get_create_agent(request: Request):
        """Форма создания нового агента.
        """
        return templates.TemplateResponse("agent/agent-create.html", {"request": request})


    @business_router.post("/agent/create")
    async def post_create_agent(
        request: Request,
        agent_name: str = Form(...),
        bot_style: str = Form(...),
        current_user: dict = Depends(get_current_user_optional),
    ):
        business_id = str(current_user.get("business_id"))
        if not business_id:
            return RedirectResponse("/business/login", status_code=303)

        # UPSERT в одну операцию
        await db_conn.execute_query("""
                INSERT INTO bots.agent_configs
                    (business_id, agent_id, agent_name, agent_style, agent_instructions, agent_tools, agent_subagents)
                VALUES ($1, $2, $3, $4, $5, $6, $7)
                ON CONFLICT (business_id)
                DO UPDATE SET
                    agent_name = EXCLUDED.agent_name,
                    agent_style = EXCLUDED.agent_style,
            """,
            params=(
                business_id,
                str(uuid.uuid4()),
                agent_name,
                bot_style,
            ),
            fetch=False
        )
        # Получим реальный agent_id из таблицы после insert/update
        row = await db_conn.execute_query("""
            SELECT agent_id FROM bots.agent_configs WHERE business_id = $1
        """, params=(business_id,)
        )
        agent_id = row[0]["agent_id"]

        # Обновим таблицу businesses
        await db_conn.execute_query("""
            UPDATE managers_and_businesses.businesses
                SET agent_id = $1
            WHERE business_id = $2
            """,
            params=(agent_id, business_id),
            fetch=False
        )
        return RedirectResponse("/agent/dashboard", status_code=303)


    @business_router.get("/agent/dashboard", response_class=HTMLResponse)
    async def get_agent_dashboard(request: Request, current_user: dict = Depends(get_current_user_optional)):
        """Дашборд агента.
        """
        business_id = str(current_user.get("business_id"))
        if not business_id:
            return RedirectResponse(url=f"/business/login", status_code=303)
        logging.info(f"business_id {business_id}")
        
        try:
            # Проверяем наличие агента
            result_agent_id = await db_conn.execute_query("""
                SELECT agent_id FROM bots.agent_configs WHERE business_id = $1
            """, params=(business_id,)
            )
            logging.debug(f"business_id: {business_id}, result_agent_id: {result_agent_id}")

            if not result_agent_id:
                return RedirectResponse(url="/agent", status_code=303)
            return templates.TemplateResponse("agent/agent-staff.html", {"request": request})
        except Exception as e:
            logging.error(f"Ошибка при получении дашборда агента: {e}")
            raise HTTPException(status_code=500, detail="Внутренняя ошибка сервера")


    @business_router.get("/agent/edit", response_class=HTMLResponse)
    async def get_agent_edit(
        request: Request,
        # user_instructions: str = Form(...),
        # selected_tools: json = Form(...),
        # selected_subagents: json = Form(...),
        current_user: dict = Depends(get_current_user_optional)
    ):
        """Редактирование настроек агента.
        """
        business_id = str(current_user.get("business_id"))
        if not business_id:
            return RedirectResponse(url=f"/business/login", status_code=303)
        
        # await db_conn.execute_query("""
        #         INSERT INTO bots.agent_configs
        #             (business_id, agent_id, agent_instructions, agent_tools, agent_subagents)
        #         VALUES ($1, $2, $3, $4, $5)
        #         ON CONFLICT (business_id)
        #         DO UPDATE SET
        #             agent_instructions = EXCLUDED.agent_instructions,
        #             agent_tools = EXCLUDED.agent_tools,
        #             agent_subagents = EXCLUDED.agent_subagents;
        #     """,
        #     params=(
        #         business_id,
        #         str(uuid.uuid4()),
        #         json.dumps(user_instructions),
        #         json.dumps(selected_tools),
        #         json.dumps(selected_subagents),
        #     ),
        #     fetch=False
        # )

        return templates.TemplateResponse("agent/agent-edit.html", {"request": request})


    @business_router.get("/agent/tariff", response_class=HTMLResponse)
    async def get_agent_tariff(request: Request):
        """Страница тарифов агента.
        """
        return templates.TemplateResponse("agent/agent-tariff.html", {"request": request})


    @business_router.get("/agent/skills", response_class=HTMLResponse)
    async def get_agent_skills(request: Request):
        """Управление навыками агента.
        """
        return templates.TemplateResponse("agent/agent-skills.html", {"request": request})