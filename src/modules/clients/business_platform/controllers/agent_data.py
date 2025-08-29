import asyncio
import io
import json
import re
import uuid
import logging
import pandas
from typing import Any, List, Dict, Optional
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, HttpUrl, ValidationError
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

from src.modules.clients.chat.controllers.conn_manager import WSCONN_BUSINESS
from src.modules.auth.whatsapp.whatsapp import send_whatsapp_message
from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity


class ScheduleItem(BaseModel):
    day_start: str
    day_end: str
    time_start: str
    time_end: str

def agent_data(business_router: APIRouter, templates: Jinja2Templates):
    @business_router.get("/business/agent/scripts", response_class=HTMLResponse)
    async def get_agent_scripts(request: Request, current_user: dict = Depends(get_current_entity)):
        """Воронка и скрипты продаж"""
        if not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)

        # Проверяем, есть ли agent_id и business_id
        agent_id = current_user.get("agent_id")
        business_id = current_user.get("business_id")
        if not agent_id or not business_id:
            request.session["error"] = "У вас нету AI-агента, создайте его"
            return RedirectResponse(url="/business/agent/create", status_code=303)
    
        try:
            row = await db_conn.execute_query("""
                SELECT agent_scripts 
                FROM bots.agent_configs 
                WHERE business_id = $1 AND agent_id = $2
            """, params=(str(business_id), str(agent_id),), fetch=True)
        except Exception as e:
            logging.error(f"Ошибка при загрузке скриптов для {business_id}: {e}", exc_info=True)
            request.session["error"] = "Ошибка при загрузке скриптов"
            return RedirectResponse("/business/agent/dashboard", status_code=303)
        scripts = json.loads(row[0]["agent_scripts"]) if row else []

        return templates.TemplateResponse("agent/agent-scripts.html", {
            "request": request, "scripts": scripts
        })

    @business_router.post("/business/agent/scripts")
    async def post_agent_scripts(request: Request, current_user: dict = Depends(get_current_entity)):
        """Сохранение скриптов продаж из JS"""
        if not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)

        # Проверяем, есть ли agent_id и business_id
        agent_id = current_user.get("agent_id")
        business_id = current_user.get("business_id")
        if not agent_id or not business_id:
            request.session["error"] = "У вас нету AI-агента, создайте его"
            return RedirectResponse(url="/business/agent/create", status_code=303)
        
        payload_list = await request.json()
        payload = json.dumps(payload_list, ensure_ascii=False)

        try:
            await db_conn.execute_query("""
                UPDATE bots.agent_configs 
                    SET agent_scripts = $1, updated_at = CURRENT_TIMESTAMP
                WHERE business_id = $2 AND agent_id = $3
            """, params=(payload, business_id, agent_id,), fetch=False)
            return JSONResponse(status_code=200, content={"status": "ok"})
        except Exception as e:
            logging.error(f"Ошибка при сохранении скриптов для {business_id}: {e}", exc_info=True)
            return JSONResponse(status_code=500, content={"detail": "Ошибка сервера"})


    @business_router.get("/business/agent/edit", response_class=HTMLResponse)
    async def get_agent_edit(request: Request, current_user: dict = Depends(get_current_entity)):
        """Редактирование настроек агента"""
        if current_user is None:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="business/login", status_code=303)
        business_id = current_user.get("business_id")
        
        # Проверяем, есть ли agent_business_data, если нету - создаем новый
        result = await db_conn.execute_query("""
            SELECT agent_business_data 
            FROM bots.agent_configs 
            WHERE business_id = $1
        """, params=(business_id,), fetch=True)
        if result:
            raw = result[0]["agent_business_data"]
            try:
                data = raw if isinstance(raw, dict) else json.loads(raw)
            except json.JSONDecodeError:
                logging.error(f"Не удалось распарсить agent_business_data: {raw}")
                data = {}
        else:
            data = {
                "business_name": "",
                "business_niche": "",
                "business_description": "",
                "business_address": "",
                "business_payment": [],
                "business_delivery": [],
                "business_schedule": [],
                "business_phones": [],
                "business_links": []
            }
        
        return templates.TemplateResponse("agent/agent-data.html", {
            "request": request, "agent_data": data
        })


    @business_router.post("/business/agent/edit")
    async def post_agent_edit(
        request: Request,
        business_name: str = Form(...),
        business_niche: str = Form(...),
        business_address: str = Form(...),
        business_description: Optional[str] = Form(None),
        payment: List[str] = Form(default=[]),
        delivery: List[str] = Form(default=[]),
        phones: List[str] = Form(default=[], alias="phones[]"),
        link_types: List[str] = Form(default=[], alias="link_types[]"),
        link_urls: List[str] = Form(default=[], alias="link_urls[]"),
        current_user: dict = Depends(get_current_entity)
    ):
        if not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)

        # Проверяем, есть ли agent_id и business_id
        agent_id = current_user.get("agent_id")
        business_id = current_user.get("business_id")
        if not agent_id or not business_id:
            request.session["error"] = "У вас нету AI-агента, создайте его"
            return RedirectResponse(url="/business/agent/create", status_code=303)

        # Фильтрация телефонов
        phones = [p for p in phones if p.strip()]
        
        # Обработка ссылок
        valid_links = []
        for t, u in zip(link_types, link_urls):
            if not u.strip():
                continue
            try:
                parsed_url = HttpUrl(u)
                valid_links.append({"type": t, "url": str(parsed_url)})
            except ValidationError:
                raise HTTPException(status_code=422, detail=f"Некорректный URL: {u}")

        # Обработка расписания вручную из формы
        schedule_items = {}
        form_data = await request.form()
        for key, val in form_data.multi_items():
            if key.startswith("schedule["):
                idx = key.split("[")[1].split("]")[0]
                field = key.split(".")[1]
                schedule_items.setdefault(idx, {})[field] = val

        schedule = list(schedule_items.values())

        # Собираем новый бизнес-словарь
        business_data = {
            "business_name": business_name,
            "business_niche": business_niche,
            "business_description": business_description,
            "business_address": business_address,
            "business_payment": payment,
            "business_delivery": delivery,
            "business_schedule": schedule,
            "business_phones": phones,
            "business_links": valid_links,
        }
        agent_business_data = json.dumps(business_data, ensure_ascii=False)
        logging.info(f"\n\n\n=== business_data: {business_data}===\n\n\n")

        await db_conn.execute_query("""
            INSERT INTO bots.agent_configs (
                business_id, agent_id, agent_business_data
            ) VALUES ($1, $2, $3::jsonb)
            ON CONFLICT ON CONSTRAINT agent_configs_business_agent_key
            DO UPDATE 
                SET agent_business_data = EXCLUDED.agent_business_data;
        """, params=(business_id, agent_id, agent_business_data), fetch=False)

        return RedirectResponse(url="/business/agent/knowledge", status_code=303)



    @business_router.get("/business/agent/skills", response_class=HTMLResponse)
    async def get_agent_skills(request: Request, current_user: dict = Depends(get_current_entity)):
        """Управление навыками агента"""
        if not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        
        # Проверяем, есть ли agent_id и business_id
        agent_id = current_user.get("agent_id")
        business_id = current_user.get("business_id")
        if not agent_id or not business_id:
            request.session["error"] = "У вас нету AI-агента, создайте его"
            return RedirectResponse(url="/business/agent/create", status_code=303)
        
        selected_tools = []
        selected_subagents = []
        await db_conn.execute_query("""
            INSERT INTO bots.agent_configs (
                business_id, agent_id, agent_tools, agent_subagents)
            VALUES ($1, $2, $3, $4)
            ON CONFLICT ON CONSTRAINT agent_configs_business_agent_key
            DO UPDATE SET
                agent_tools = EXCLUDED.agent_tools,
                agent_subagents = EXCLUDED.agent_subagents;
        """, params=(business_id, agent_id, json.dumps(selected_tools), json.dumps(selected_subagents),), fetch=False)

        return templates.TemplateResponse("agent/agent-skills.html", {"request": request})


    @business_router.get("/business/agent/skills/new", response_class=HTMLResponse)
    async def get_agent_skills(request: Request, current_user: dict = Depends(get_current_entity)):
        """Управление навыками агента"""
        if not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        
        # Проверяем, есть ли agent_id и business_id
        agent_id = current_user.get("agent_id")
        business_id = current_user.get("business_id")
        if not agent_id or not business_id:
            request.session["error"] = "У вас нету AI-агента, создайте его"
            return RedirectResponse(url="/business/agent/create", status_code=303)
        
        selected_tools = []
        selected_subagents = []
        await db_conn.execute_query("""
            INSERT INTO bots.agent_configs (
                business_id, agent_id, agent_tools, agent_subagents)
            VALUES ($1, $2, $3, $4)
            ON CONFLICT ON CONSTRAINT agent_configs_business_agent_key
            DO UPDATE SET
                agent_tools = EXCLUDED.agent_tools,
                agent_subagents = EXCLUDED.agent_subagents;
        """, params=(business_id, agent_id, json.dumps(selected_tools), json.dumps(selected_subagents),), fetch=False)

        return templates.TemplateResponse("agent/agent-new-skills.html", {"request": request})
    

    @business_router.get("/business/agent/mailing", response_class=HTMLResponse)
    async def get_waba_mailing(request: Request, current_user: dict = Depends(get_current_entity)):
        if not current_user:
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)

        business_id = current_user.get("business_id")

        rows = await db_conn.execute_query("""
            SELECT waba_access_token
            FROM services.whatsapp
            WHERE waba_id = $1
        """, (business_id,))
        if not rows:
            return HTMLResponse(content="WABA не найден", status_code=404)

        name_templates = []

        return templates.TemplateResponse(
            "agent-mailing.html", {"request": request, "name_templates": name_templates}
        )