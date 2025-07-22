import json
import uuid
import logging
from typing import List, Dict, Optional
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, HttpUrl, ValidationError
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi import APIRouter, Depends, Form, HTTPException, Request

from src.database.db_connection import db_conn
from src.modules.bots.agent_instructions import agent_config
from src.modules.auth.auth_mixai.utils.token_security import get_current_user_optional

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
        current_user: dict = Depends(get_current_user_optional)
    ):
        if not current_user:
            return RedirectResponse(url="/business/login", status_code=303)
        business_id = str(current_user.get("business_id"))
        agent_id = str(current_user.get("agent_id"))
        if not agent_id:
            return RedirectResponse(url="/business/login", status_code=303)

        # Фильтрация телефонов
        phones = [phone for phone in phones if phone.strip()]
        
        # Обработка ссылок
        valid_links = []
        filtered_links = [(t, u) for t, u in zip(link_types, link_urls) if u.strip()]
        for t, u in filtered_links:
            try:
                parsed_url = HttpUrl(u)
                valid_links.append({"type": t, "url": str(parsed_url)})
            except ValidationError:
                raise HTTPException(status_code=422, detail=f"Некорректный URL: {u}")

        # Обработка расписания вручную из формы
        schedule = []
        schedule_dict = {}
        form_data = await request.form()
        for key in form_data:
            if key.startswith("schedule["):
                index = key.split("[")[1].split("]")[0]
                field = key.split(".")[1]
                schedule_dict.setdefault(index, {})[field] = form_data[key]
                # if index not in schedule_dict:
                    # schedule_dict[index] = {}
                # schedule_dict[index][field] = form_data[key]
        schedule = [ScheduleItem(**item) for item in schedule_dict.values()]

        # Подготовка JSON строк для agent_instructions
        business_data = {
            "business_name": business_name,
            "business_niche": business_niche,
            "business_description": business_description,
            "business_address": business_address,
            "business_payment": payment,
            "business_delivery": delivery,
            "business_schedule": [item.model_dump() for item in schedule],
            "business_phones": phones,
            "business_links": valid_links,
        }
        agent_business = json.dumps(business_data, ensure_ascii=False)
        logging.info(f"\n\n\n=== agent_business: {agent_business}===\n\n\n")

        business_payment = json.dumps(payment, ensure_ascii=False)
        business_delivery = json.dumps(delivery, ensure_ascii=False)
        business_phones = json.dumps(phones, ensure_ascii=False)
        business_links = json.dumps(valid_links, ensure_ascii=False)
        business_schedule = json.dumps([item.model_dump() for item in schedule], ensure_ascii=False)
        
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
        """, params=(agent_id, business_id, business_name, business_niche, business_description,
            business_address, business_payment, business_delivery, business_schedule,
            business_phones, business_links), fetch=False)

        # Подготовка JSON строк для agent_instructions
        business_data = {
            "business_name": business_name,
            "business_niche": business_niche,
            "business_description": business_description,
            "business_address": business_address,
            "business_payment": business_payment,
            "business_delivery": business_delivery,
            "business_schedule": business_schedule,
            "business_phones": business_phones,
            "business_links": business_links,
        }
        agent_business_data = json.dumps(business_data, ensure_ascii=False)
        logging.info(f"\n\n\n=== agent_business_data: {agent_business_data}===\n\n\n")


        await db_conn.execute_query("""
            INSERT INTO bots.agent_configs (business_id, agent_id, agent_business_data)
            VALUES ($1, $2, $3)
            ON CONFLICT (business_id, agent_id)
            DO UPDATE SET agent_business_data = EXCLUDED.agent_business_data;
        """, params=(business_id, agent_id, agent_business_data), fetch=False)

        agent_instructions = await agent_config(
            business_name, 
            business_niche, 
            business_description, 
            business_address, 
            ", ".join(payment) or "", 
            ", ".join(delivery) or "", 
            [item.model_dump() for item in schedule], 
            ", ".join(phones) or "",
            ", ".join(f"{l['type']}: {l['url']}" for l in valid_links) or ""
        )
        # logging.info(agent_instructions)

        # await db_conn.execute_query("""
        #     INSERT INTO bots.agent_configs (business_id, agent_id, agent_instructions)
        #     VALUES ($1, $2, $3)
        #     ON CONFLICT (business_id, agent_id)
        #     DO UPDATE SET agent_instructions = EXCLUDED.agent_instructions;
        # """, params=(business_id, agent_id, agent_instructions), fetch=False)

        return RedirectResponse(url="/business/agent", status_code=303)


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
        """, params=(
            business_id,
            agent_id,
            json.dumps(selected_tools),
            json.dumps(selected_subagents),
        ), fetch=False)

        return templates.TemplateResponse("agent/agent-skills.html", {"request": request})