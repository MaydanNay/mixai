import json
import uuid
import logging
from typing import Any, List, Dict, Optional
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

def agent_data(business_router: APIRouter, templates: Jinja2Templates):
    @business_router.get("/business/agent/edit", response_class=HTMLResponse)
    async def get_agent_edit(request: Request, current_user: dict = Depends(get_current_user_optional)):
        """Редактирование настроек агента"""
        business_id = str(current_user.get("business_id"))
        if not business_id:
            return RedirectResponse(url=f"/business/login", status_code=303)
        
        # Проверяем, есть ли agent_id, если нету, то создаем новый
        result = await db_conn.execute_query("""
            SELECT agent_id, agent_business_data FROM bots.agent_configs WHERE business_id = $1
        """, params=(business_id,))
        agent_id = result[0]["agent_id"] if result else str(uuid.uuid4())

        # Извлекаем данные агента
        row = await db_conn.execute_query("""
            SELECT * FROM bots.agent_instructions WHERE business_id = $1 AND agent_id = $2
        """, params=(business_id, agent_id))

        if row:
            agent_id = row[0]["agent_id"]
            raw = row[0]["agent_business_data"]
            if isinstance(raw, str):
                data: Dict[str, Any] = json.loads(raw)
            else:
                data = raw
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
            
        return templates.TemplateResponse(
            "agent/agent-data.html", {"request": request, "agent_data": data}
        )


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