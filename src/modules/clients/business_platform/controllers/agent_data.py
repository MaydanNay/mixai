import json
import uuid
import logging
from pydantic import BaseModel
from typing import List, Dict, Optional
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi import APIRouter, Depends, Form, HTTPException, Request

from src.database.db_connection import db_conn
from src.modules.bots.foryouflowers.agent_instructions import agent_config
from src.modules.auth.auth_mixai.utils.token_security import get_current_user_optional

# Настройка логирования
logging.basicConfig(level=logging.INFO)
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
    @business_router.get("/agent/edit", response_class=HTMLResponse)
    async def get_agent_edit(request: Request, current_user: dict = Depends(get_current_user_optional)):
        """Редактирование настроек агента."""
        business_id = str(current_user.get("business_id"))
        if not business_id:
            return RedirectResponse(url=f"/business/login", status_code=303)
        return templates.TemplateResponse("agent/agent-edit.html", {"request": request})

    @business_router.post("/agent/edit")
    async def post_agent_edit(data: AgentData, current_user: dict = Depends(get_current_user_optional)):
        if not current_user:
            return RedirectResponse(url=f"/business/login", status_code=303)
        
        business_id = str(current_user.get("business_id"))
        if not business_id:
            return RedirectResponse(url=f"/business/login", status_code=303)
    
        # Проверяем, есть ли agent_id, если нет — создаем новый
        result = await db_conn.execute_query("""
            SELECT agent_id FROM bots.agent_configs WHERE business_id = $1
        """, params=(business_id,))
        agent_id = result[0]["agent_id"] if result else str(uuid.uuid4())

        business_name: str = data.business_name
        business_niche: str = data.business_niche
        business_description: str = data.business_description
        business_address: str = data.business_address
        business_payment: str = json.dumps(data.payment)
        business_delivery: str = json.dumps(data.delivery)
        business_schedule: json = json.dumps([item.model_dump() for item in data.schedule])
        business_phones: str = json.dumps(data.phones)
        business_links: str = json.dumps(data.links)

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
        logger.info(f"business_name {json.dumps(business_name, indent=4, ensure_ascii=False)}")
        logger.info(f"business_niche {json.dumps(business_niche, indent=4, ensure_ascii=False)}")
        logger.info(f"business_description {json.dumps(business_description, indent=4, ensure_ascii=False)}")
        logger.info(f"business_address {json.dumps(business_address, indent=4, ensure_ascii=False)}")
        logger.info(f"business_payment {json.dumps(business_payment, indent=4, ensure_ascii=False)}")
        logger.info(f"business_delivery {json.dumps(business_delivery, indent=4, ensure_ascii=False)}")
        logger.info(f"business_schedule {json.dumps(business_schedule, indent=4, ensure_ascii=False)}")
        logger.info(f"business_phones {json.dumps(business_phones, indent=4, ensure_ascii=False)}")
        logger.info(f"business_links {json.dumps(business_links, indent=4, ensure_ascii=False)}")

        await db_conn.execute_query("""
                INSERT INTO bots.agent_configs
                    (business_id, agent_id, agent_instructions)
                VALUES ($1, $2, $3)
                ON CONFLICT (business_id, agent_id)
                DO UPDATE SET
                    agent_instructions = EXCLUDED.agent_instructions;
            """,
            params=(
                business_id,
                agent_id,
                json.dumps(agent_instructions),
            ), fetch=False)

    @business_router.get("/agent/skills", response_class=HTMLResponse)
    async def get_agent_skills(request: Request, current_user: dict = Depends(get_current_user_optional)):
        """Управление навыками агента.
        """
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
                agent_id,
                business_id,
                json.dumps(selected_tools),
                json.dumps(selected_subagents),
            ), fetch=False)
        return templates.TemplateResponse("agent/agent-skills.html", {"request": request})