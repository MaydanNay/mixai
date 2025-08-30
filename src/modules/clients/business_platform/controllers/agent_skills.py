import re
import json
import uuid
import logging
import datetime
from uuid import UUID
from pydantic import BaseModel
from fastapi.templating import Jinja2Templates
from fastapi import APIRouter, Depends, Form, Path, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

from src.database.db_connection import db_conn
from src.modules.auth.auth_mixai.utils.unified_verification import get_current_entity
from src.modules.clients.business_platform.controllers.agent_knowledge import serialize_record

ROLE_LABELS = {
    "main": "Главный AI-агент",
    "consultant": "AI-консультант",
    "salesperson": "AI-продавец",
    "recruiter": "AI-рекрутер",
}
STYLE_LABELS = {
    "nonformal": "Не формальный",
    "formal": "Формальный",
    "personal": "Персональный"
}
STYLE_LABELS_REVERSE = {v: k for k, v in STYLE_LABELS.items()}


def agent_skills(agent_router: APIRouter, templates: Jinja2Templates):
    @agent_router.get("/business/agent/skills", response_class=HTMLResponse)
    async def get_agent_skills(
        request: Request, 
        agent_id: uuid.UUID, 
        current_user: dict = Depends(get_current_entity)
    ):
        """Управление навыками агента"""
        if not current_user or not current_user.get("business_id"):
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)
        
        # Проверяем, есть ли agent_id и business_id
        agent_id = str(agent_id)
        business_id = current_user.get("business_id")
        if not agent_id or not business_id:
            request.session["error"] = "У вас нету AI-агента, создайте его"
            return RedirectResponse(url="/business/agent/create", status_code=303)
        
        try:
            rows = await db_conn.execute_query("""
                SELECT agent_id, agent_name, agent_style, agent_role, agent_role_key,
                    agent_active, agent_icon, is_main, agent_channels, created_at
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

        agent_row = serialize_record(rows[0])

        # Нормализация agent_channels
        try:
            ch = agent_row.get("agent_channels") or []
            if isinstance(ch, str):
                try:
                    ch = json.loads(ch)
                except Exception:
                    ch = []
            if not isinstance(ch, (list, tuple)):
                ch = []
        except Exception:
            ch = []
        agent_row["agent_channels"] = ch
        # agent_row["agent_role"] = ROLE_LABELS.get(agent_row.get("agent_role"), agent_row.get("agent_role"))
        # agent_row["agent_role_key"] = agent_row.get("agent_role_key") or ""

        agent_row["agent_role"] = ROLE_LABELS.get(agent_row.get("agent_role_key"), agent_row.get("agent_role"))
        agent_row["agent_role_key"] = agent_row.get("agent_role_key") or ""
        raw_style = agent_row.get("agent_style") or ""
        if raw_style in STYLE_LABELS:
            style_key = raw_style
        else:
            style_key = STYLE_LABELS_REVERSE.get(raw_style, "")
        agent_row["agent_style_key"] = style_key
        agent_row["agent_style"] = STYLE_LABELS.get(style_key, raw_style)

        return templates.TemplateResponse("agent/agent-skills.html", {"request": request, "agent": agent_row})


    @agent_router.get("/business/agent/skills/new", response_class=HTMLResponse)
    async def get_agent_skills(request: Request, current_user: dict = Depends(get_current_entity)):
        """Управление навыками агента"""
        if not current_user or not current_user.get("business_id"):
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

        return templates.TemplateResponse("agent/agent-new-skills.html", {
            "request": request
        })
    

    @agent_router.get("/business/agent/mailing", response_class=HTMLResponse)
    async def get_waba_mailing(request: Request, current_user: dict = Depends(get_current_entity)):
        if not current_user or not current_user.get("business_id"):
            request.session["error"] = "Авторизуйтесь как бизнес-аккаунт пожалуйста"
            return RedirectResponse(url="/business/login", status_code=303)

        business_id = current_user.get("business_id")

        # rows = await db_conn.execute_query("""
        #     SELECT whatsapp_phone
        #     FROM services.whatsapp
        #     WHERE business_id = $1
        # """, (business_id,))
        # if not rows:
            # return HTMLResponse(content="whatsapp_phone не найден", status_code=404)

        return templates.TemplateResponse("agent/agent-mailing.html", {
            "request": request
        })