import json
import uuid
import logging
from aiohttp import request
from pydantic import BaseModel, HttpUrl
from typing import List, Dict, Optional
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi import APIRouter, Depends, Form, HTTPException, Request

from src.database.db_connection import db_conn
from src.modules.bots.agent_instructions import agent_config
from src.modules.auth.auth_mixai.utils.token_security import get_current_user_optional

# Настройка логирования
logging.basicConfig(level=logging.INFO, encoding="utf-8")
logger = logging.getLogger(__name__)

# Модель для данных агента
class ScheduleItem(BaseModel):
    day_start: str
    day_end: str
    time_start: str
    time_end: str

class AgentData(BaseModel):
    business_name: str
    business_niche: str
    business_address: str
    business_description: Optional[str] = None
    payment: List[str] = []
    delivery: List[str] = []
    phones: List[str] = []
    links: List[Dict[str, str]] = []
    schedule: List[ScheduleItem] = []

def agent_data(business_router: APIRouter, templates: Jinja2Templates):
    @business_router.get("/business/agent/edit", response_class=HTMLResponse)
    async def get_agent_edit(request: Request, current_user: dict = Depends(get_current_user_optional)):
        """Редактирование настроек агента"""
        business_id = str(current_user.get("business_id"))
        if not business_id:
            return RedirectResponse(url=f"/business/login", status_code=303)
        
        # Проверяем, есть ли agent_id, если нету, то создаем новый
        result = await db_conn.execute_query("""
            SELECT agent_id FROM bots.agent_configs WHERE business_id = $1
        """, params=(business_id,))
        agent_id = result[0]["agent_id"] if result else str(uuid.uuid4())

        # Извлекаем данные агента
        last_agent_data = await db_conn.execute_query("""
            SELECT * FROM bots.agent_instructions WHERE business_id = $1 AND agent_id = $2
        """, params=(business_id, agent_id))

        if last_agent_data:
            agent_data = dict(last_agent_data[0])
            agent_data["business_payment"] = json.loads(agent_data.get("business_payment", "[]"))
            agent_data["business_delivery"] = json.loads(agent_data.get("business_delivery", "[]"))
            agent_data["business_schedule"] = json.loads(agent_data.get("business_schedule", "[]"))
            agent_data["business_phones"] = json.loads(agent_data.get("business_phones", "[]"))
            agent_data["business_links"] = json.loads(agent_data.get("business_links", "[]"))
        else:
            agent_data = {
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

        return templates.TemplateResponse(
            "agent/agent-data.html", {"request": request, "agent_data": agent_data})


    # @business_router.post("/business/agent/edit")
    # async def post_agent_edit(
    #         data: AgentData, 
    #         phones: List[str] = Form(...),
    #         link_types: List[str] = Form(...),
    #         link_urls: List[HttpUrl] = Form(...),
    #         current_user: dict = Depends(get_current_user_optional)
    #     ):
    #     if not current_user:
    #         return RedirectResponse(url=f"/business/login", status_code=303)

    #     business_id = str(current_user.get("business_id"))
    #     if not business_id:
    #         return RedirectResponse(url=f"/business/login", status_code=303)
    
    #     links = [{"type": t, "url": u} for t,u in zip(link_types, link_urls)]

    #     # Проверяем, есть ли agent_id, если нет — создаем новый
    #     result = await db_conn.execute_query("""
    #         SELECT agent_id FROM bots.agent_configs WHERE business_id = $1
    #     """, params=(business_id,))

    #     payload = data.model_dump()
    #     logging.info(f"[data]: {json.dumps(payload, indent=4, ensure_ascii=False)}")

    #     agent_id = result[0]["agent_id"] if result else str(uuid.uuid4())
    #     business_name: str = data.business_name
    #     business_niche: str = data.business_niche
    #     business_description: str = data.business_description
    #     business_address: str = data.business_address
    #     business_payment: str = json.dumps(data.payment)
    #     business_delivery: str = json.dumps(data.delivery)
    #     business_schedule: json = json.dumps([item.model_dump() for item in data.schedule])
    #     business_phones: str = json.dumps(data.phones)
    #     business_links: str = json.dumps(data.links)

    #     agent_instructions = await agent_config(
    #         business_name, 
    #         business_niche, 
    #         business_description, 
    #         business_address, 
    #         business_payment, 
    #         business_delivery, 
    #         business_schedule, 
    #         business_phones,
    #         business_links)

    #     await db_conn.execute_query("""
    #         INSERT INTO bots.agent_instructions(
    #             agent_id,
    #             business_id, 
    #             business_name, 
    #             business_niche, 
    #             business_description, 
    #             business_address, 
    #             business_payment, 
    #             business_delivery, 
    #             business_schedule, 
    #             business_phones,
    #             business_links)
    #         VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
    #         ON CONFLICT (agent_id, business_id)
    #         DO UPDATE SET
    #             business_name = EXCLUDED.business_name, 
    #             business_niche = EXCLUDED.business_niche, 
    #             business_description = EXCLUDED.business_description, 
    #             business_address = EXCLUDED.business_address, 
    #             business_payment = EXCLUDED.business_payment, 
    #             business_delivery = EXCLUDED.business_delivery, 
    #             business_schedule = EXCLUDED.business_schedule, 
    #             business_phones = EXCLUDED.business_phones,
    #             business_links = EXCLUDED.business_links;
    #     """,
    #     params=(
    #         agent_id,
    #         business_id,
    #         business_name, 
    #         business_niche, 
    #         business_description, 
    #         business_address, 
    #         business_payment, 
    #         business_delivery, 
    #         business_schedule, 
    #         business_phones,
    #         business_links,
    #     ), fetch=False)
        
    #     await db_conn.execute_query("""
    #         INSERT INTO bots.agent_configs
    #             (business_id, agent_id, agent_instructions)
    #         VALUES ($1, $2, $3)
    #         ON CONFLICT (business_id, agent_id)
    #         DO UPDATE SET
    #             agent_instructions = EXCLUDED.agent_instructions;
    #     """,
    #     params=(
    #         business_id,
    #         agent_id,
    #         json.dumps(agent_instructions),
    #     ), fetch=False)


    @business_router.post("/business/agent/edit")
    async def post_agent_edit(
        business_name: str = Form(...),
        business_niche: str = Form(...),
        business_address: str = Form(...),
        business_description: Optional[str] = Form(None),
        payment: List[str] = Form(default=[]),
        delivery: List[str] = Form(default=[]),
        phones: List[str] = Form(...),
        link_types: List[str] = Form(...),
        link_urls: List[HttpUrl] = Form(...),
        current_user: dict = Depends(get_current_user_optional)
    ):
        if not current_user:
            return RedirectResponse(url="/business/login", status_code=303)

        business_id = str(current_user.get("business_id"))
        if not business_id:
            return RedirectResponse(url="/business/login", status_code=303)

        links = [{"type": t, "url": str(u)} for t, u in zip(link_types, link_urls)]

        # Обработка расписания вручную из формы
        form_data = await request.form()
        schedule = []
        schedule_dict = {}
        for key in form_data:
            if key.startswith("schedule["):
                index = key.split("[")[1].split("]")[0]
                field = key.split(".")[1]
                if index not in schedule_dict:
                    schedule_dict[index] = {}
                schedule_dict[index][field] = form_data[key]
        schedule = [ScheduleItem(**item) for item in schedule_dict.values()]

        result = await db_conn.execute_query("""
            SELECT agent_id FROM bots.agent_configs WHERE business_id = $1
        """, params=(business_id,))
        agent_id = result[0]["agent_id"] if result else str(uuid.uuid4())

        business_payment = json.dumps(payment)
        business_delivery = json.dumps(delivery)
        business_schedule = json.dumps([item.model_dump() for item in schedule])
        business_phones = json.dumps(phones)
        business_links = json.dumps(links)

        agent_instructions = await agent_config(
            business_name, 
            business_niche, 
            business_description, 
            business_address, 
            business_payment, 
            business_delivery, 
            business_schedule, 
            business_phones,
            business_links
        )

        await db_conn.execute_query("""
            INSERT INTO bots.agent_instructions(
                agent_id, business_id, business_name, business_niche, business_description,
                business_address, business_payment, business_delivery, business_schedule,
                business_phones, business_links)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
            ON CONFLICT (agent_id, business_id)
            DO UPDATE SET
                business_name = EXCLUDED.business_name,
                business_niche = EXCLUDED.business_niche,
                business_description = EXCLUDED.business_description,
                business_address = EXCLUDED.business_address,
                business_payment = EXCLUDED.business_payment,
                business_delivery = EXCLUDED.business_delivery,
                business_schedule = EXCLUDED.business_schedule,
                business_phones = EXCLUDED.business_phones,
                business_links = EXCLUDED.business_links;
        """, params=(
            agent_id, business_id, business_name, business_niche, business_description,
            business_address, business_payment, business_delivery, business_schedule,
            business_phones, business_links
        ), fetch=False)

        await db_conn.execute_query("""
            INSERT INTO bots.agent_configs (business_id, agent_id, agent_instructions)
            VALUES ($1, $2, $3)
            ON CONFLICT (business_id, agent_id)
            DO UPDATE SET agent_instructions = EXCLUDED.agent_instructions;
        """, params=(business_id, agent_id, json.dumps(agent_instructions)), fetch=False)

        return RedirectResponse(url="/business/agent/edit", status_code=303)



    @business_router.get("/business/agent/skills", response_class=HTMLResponse)
    async def get_agent_skills(request: Request, current_user: dict = Depends(get_current_user_optional)):
        """Управление навыками агента"""
        business_id = str(current_user.get("business_id"))
        if not business_id:
            return RedirectResponse(url=f"/business/login", status_code=303)
        
        # Проверяем, есть ли agent_id, если нет — создаем новый
        result = await db_conn.execute_query("""
            SELECT agent_id FROM bots.agent_configs WHERE business_id = $1
        """, params=(business_id,))
        agent_id = result[0]["agent_id"] if result else str(uuid.uuid4())

        selected_tools = []
        selected_subagents = []

        await db_conn.execute_query("""
            INSERT INTO bots.agent_configs
                (business_id, agent_id, agent_tools, agent_subagents)
            VALUES ($1, $2, $3, $4)
            ON CONFLICT (business_id, agent_id)
            DO UPDATE SET
                agent_tools = EXCLUDED.agent_tools,
                agent_subagents = EXCLUDED.agent_subagents;
        """,
        params=(
            business_id,
            agent_id,
            json.dumps(selected_tools),
            json.dumps(selected_subagents),
        ), fetch=False)

        return templates.TemplateResponse("agent/agent-skills.html", {"request": request})