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
        # Проверяем авторизироавн ли пользователь как бизнес
        if not current_user:
            return RedirectResponse(url="/business/login", status_code=303)
        business_id = str(current_user.get("business_id"))
        if not business_id:
            return RedirectResponse(url="/business/login", status_code=303)
        
        agent_id = str(current_user.get("agent_id"))
        if not agent_id:
            return RedirectResponse(url="/business/login", status_code=303)

        logging.info(f"Raw phones: {phones}")
        logging.info(f"Raw link_types: {link_types}")
        logging.info(f"Raw link_urls: {link_urls}")

        # Фильтрация телефонов
        phones = [phone for phone in phones if phone.strip()]
        
        # Фильтрация и валидация ссылок
        filtered_links = [(t, u) for t, u in zip(link_types, link_urls) if u.strip()]
        valid_links = []
        for t, u in filtered_links:
            try:
                parsed_url = HttpUrl(u)
                valid_links.append({"type": t, "url": str(parsed_url)})
            except ValidationError:
                raise HTTPException(status_code=422, detail=f"Некорректный URL: {u}")
        links = valid_links

        # Обработка расписания вручную из формы
        schedule = []
        schedule_dict = {}
        form_data = await request.form()
        for key in form_data:
            if key.startswith("schedule["):
                index = key.split("[")[1].split("]")[0]
                field = key.split(".")[1]
                if index not in schedule_dict:
                    schedule_dict[index] = {}
                schedule_dict[index][field] = form_data[key]

        business_payment = json.dumps(payment, ensure_ascii=False)
        logging.info(business_payment)
        
        business_delivery = json.dumps(delivery, ensure_ascii=False)
        logging.info(business_delivery)

        business_phones = json.dumps(phones, ensure_ascii=False)
        logging.info(business_phones)

        business_links = json.dumps(links, ensure_ascii=False)
        logging.info(business_links)

        schedule = [ScheduleItem(**item) for item in schedule_dict.values()]
        logging.info(schedule)

        business_schedule = json.dumps([item.model_dump() for item in schedule], ensure_ascii=False)
        logging.info(business_schedule)

        logging.info(f"Loaded business_phones: {business_phones}")
        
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
            business_phones, business_links
        ), fetch=False)

        business_payment_str = ", ".join(payment) or ""
        logging.info(business_payment_str)

        business_delivery_str = ", ".join(delivery) or ""
        logging.info(business_delivery_str)

        business_phones_str = ", ".join(phones)   or ""
        logging.info(business_phones_str)

        business_links_str = ", ".join(f"{l['type']}: {l['url']}" for l in links) or ""
        logging.info(business_links_str)

        business_schedule_list = [item.model_dump() for item in schedule]
        logging.info(business_schedule_list)

        agent_instructions = await agent_config(
            business_name, 
            business_niche, 
            business_description, 
            business_address, 
            business_payment_str, 
            business_delivery_str, 
            business_schedule_list, 
            business_phones_str,
            business_links_str
        )
        # logging.info(agent_instructions)

        await db_conn.execute_query("""
            INSERT INTO bots.agent_configs (business_id, agent_id, agent_instructions)
            VALUES ($1, $2, $3)
            ON CONFLICT (business_id, agent_id)
            DO UPDATE SET agent_instructions = EXCLUDED.agent_instructions;
        """, params=(business_id, agent_id, agent_instructions), fetch=False)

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
        """, params=(
            business_id,
            agent_id,
            json.dumps(selected_tools),
            json.dumps(selected_subagents),
        ), fetch=False)

        return templates.TemplateResponse("agent/agent-skills.html", {"request": request})